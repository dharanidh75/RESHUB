"""Offline HTTP and persistence checks. No provider or network calls."""
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from time import time
from unittest import TestCase
from unittest.mock import Mock, patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import create_engine, inspect
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

with patch("sqlalchemy.create_engine", return_value=create_engine("sqlite://")):
    from app.models import Base, Folder, User, Resource
    from app.db.session import get_db
    from app.core.auth import verified_claims
    from app.core.api_errors import register_errors
    from app.core.bootstrap import check_schema
    from app.views.document_renderers import _make_docx, _make_pdf, _make_ppt, _make_spreadsheet
    from app.services.document import prepare_document
    from app.core.errors import ServiceError
    from app.services.folder import FolderService
    from app.rag.evidence import excerpts
    from app.services.resource import ResourceService
    from app.routers import auth_router, resources, drive_router, document
    from app.integrations.storage import ResourceStorage
    from app.services.user import delete_account, resolve_user


class WorkspaceTests(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
        self.addCleanup(self.engine.dispose)
        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine)
        self.addCleanup(self.db.close)
        self.user = User(id=1, firebase_uid="one", unique_id="uid", email="jd@example.org", username="JD")
        self.db.add_all([self.user, Folder(id=1, name="A & B", user_id=1),
                         Folder(id=2, name="Second", user_id=1), Folder(id=3, name="Private", user_id=2)])
        self.db.commit()
        self.files = ResourceStorage(self.root)
        self.service = ResourceService(self.db, 1, 1, self.files)
        app = FastAPI()
        register_errors(app)
        app.dependency_overrides[get_db] = lambda: self.db
        app.dependency_overrides[verified_claims] = lambda: {"uid": "one"}
        app.dependency_overrides[resources.local_storage] = lambda: self.files
        for module in (auth_router, resources, drive_router, document):
            app.include_router(module.router)
        self.client = TestClient(app)
        self.addCleanup(self.client.close)

    def test_repeat_name_and_scope(self):
        url = "/folders/1/resources/"
        with patch.object(resources, "index_resource") as index:
            for i in range(3):
                response = self.client.post(url, files={"file": ("notes.txt", f"Sample text {i}")})
                self.assertEqual(response.status_code, 201, response.text)
                self.assertFalse(response.json()["indexed"])
            self.assertEqual(index.call_count, 3)
        for i in range(3):
            self.assertEqual(self.client.get(f"{url}{i+1}/serve/").text, f"Sample text {i}")
        self.assertEqual(self.client.get("/folders/2/resources/1/serve/").status_code, 404)
        self.assertEqual(self.client.get("/folders/3/resources/").status_code, 404)

    def test_failed_upload(self):
        with patch.object(self.db, "commit", side_effect=RuntimeError("abort")):
            with self.assertRaises(RuntimeError):
                self.service.upload("paper.txt", BytesIO(b"test paper"))
        self.assertEqual(self.service.list(), [])
        self.assertFalse(list(self.root.rglob("*.txt")))

    def test_invalid_file(self):
        response = self.client.post("/folders/1/resources/", files={"file": ("wrong.pdf", b"text only")})
        self.assertEqual(response.status_code, 415)

    def test_undo_and_evidence(self):
        item = self.service.upload("paper.txt", BytesIO(b"paper content"))
        self.db.get(Resource, item.id).indexed = True
        self.db.commit()
        collection = Mock()
        collection.return_value.get.return_value = {"documents": ["paper content"]}
        self.assertTrue(excerpts(self.db, 1, 1, collection, 5))
        self.assertEqual(collection.return_value.get.call_args.kwargs["where"], {"resource_id":{"$in":[item.id]}})
        self.service.delete(item.id)
        self.assertFalse(excerpts(self.db, 1, 1, collection, 5))
        tasks = Mock()
        FolderService(self.db, 1).undo(tasks)
        self.assertEqual(self.service.download(item.id)[0].read_bytes(), b"paper content")
        tasks.add_task.assert_called_once()
        self.assertFalse(excerpts(self.db, 1, 1, collection, 5))

    def test_drive(self):
        body = dict(name="a", external_id="id", url="https://drive.google.com/sample", mime_type="text/plain")
        url = "/folders/1/drive-files"
        self.assertEqual(self.client.post(url, json=body).status_code, 200)
        self.assertEqual(len(self.client.get(url).json()), 1)
        self.assertEqual(self.client.delete("/folders/2/drive-files/1").status_code, 404)
        self.assertEqual(self.client.delete(url+"/1").status_code, 200)
        self.assertEqual(self.client.get(url).json(), [])

    def test_identity_conflict(self):
        with self.assertRaises(ServiceError):
            resolve_user(self.db, {"uid":"other","email":self.user.email})
        self.assertEqual(self.user.firebase_uid, "one")

    def test_reauthentication_and_provider_failure(self):
        provider = Mock(side_effect=RuntimeError("offline"))
        with self.assertRaises(ServiceError):
            delete_account(self.db, self.user, {"uid":"one","auth_time":0}, provider)
        provider.assert_not_called()
        with self.assertRaises(ServiceError):
            delete_account(self.db, self.user, {"uid":"one","auth_time":time()}, provider)
        provider.assert_called_once()
        self.assertIsNotNone(self.db.get(User, 1))

    def test_avatar_and_profile(self):
        with patch("app.services.user.PROFILE_ROOT", self.root):
            self.assertEqual(self.client.put("/auth/me", json={"name":"JD2"}).json()["name"],"JD2")
            url = "/auth/profile-pic"
            self.assertEqual(self.client.post(url, files={"file":("a.png",b"oops")}).status_code,400)
            buf = BytesIO()
            Image.new("RGB", (5,5)).save(buf, "JPEG")
            self.assertEqual(self.client.post(url,files={"file":("a.jpg",buf.getvalue())}).status_code,200)
            self.assertTrue(self.client.get(url+"/1").content.startswith(b"\x89PNG"))
            self.assertEqual(self.client.delete(url).status_code,200)

    def test_document_endpoint_scope_and_validation(self):
        url = "/folders/{}/generate-document/"
        self.assertEqual(self.client.post(url.format(3)).status_code, 404)
        self.assertEqual(self.client.post(url.format(1)).status_code, 422)
        self.assertEqual(self.client.post(url.format(1) + "?mode=unknown").status_code, 422)

    def test_export(self):
        from app.models import Note
        from test_reports import reply
        from docx import Document
        from pptx import Presentation
        from openpyxl import load_workbook
        from pypdf import PdfReader
        self.db.add(Note(folder_id=1, title="Input", content="Evidence"))
        self.db.commit()
        folder, report = prepare_document(self.db, 1, 1, complete=Mock(return_value=reply(text="=1+2")))
        pdf = PdfReader(_make_pdf(folder, [], report))
        self.assertIn("Contents", pdf.pages[0].extract_text())
        self.assertIn("=1+2 [1]", pdf.pages[1].extract_text())
        self.assertIn("Input", Document(_make_docx(folder, report)).paragraphs[-1].text)
        slides = Presentation(_make_ppt(folder, report)).slides
        self.assertIn("Evidence", slides[1].notes_slide.notes_text_frame.text)
        cell = load_workbook(_make_spreadsheet(folder, report)).active["B2"]
        self.assertEqual((cell.value, cell.data_type), ("=1+2", "s"))

    def test_schema_check_is_read_only(self):
        check_schema(self.engine, Base.metadata)
        empty = create_engine("sqlite://")
        self.addCleanup(empty.dispose)
        with self.assertRaises(RuntimeError):
            check_schema(empty, Base.metadata)
        self.assertFalse(inspect(empty).get_table_names())

    def test_legacy_identity_without_memory_id(self):
        self.user.unique_id = None
        self.db.commit()
        first = resolve_user(self.db, {"uid":"one"}).unique_id
        self.assertTrue(first)
        self.assertEqual(first, resolve_user(self.db, {"uid":"one"}).unique_id)

    def test_both_retrieval_paths_filter_deleted_resources(self):
        from app.rag.retrieval import retrieve
        store = Mock()
        store.count.return_value = 2
        store.query.return_value = dict(ids=[[]], documents=[[]], metadatas=[[]])
        store.get.return_value = dict(ids=[], documents=[], metadatas=[])
        where = {"resource_id": {"$in": [4]}}
        self.assertEqual(retrieve(store, Mock(), "evidence", 1, where=where), [])
        self.assertEqual(store.query.call_args.kwargs["where"], where)
        self.assertEqual(store.get.call_args.kwargs["where"], where)

    def test_item_tool_scope_and_exact_match(self):
        from app.agents.item_tools import item_tool
        def run(action, name, owner=1):
            return item_tool(action, {"todo_name": name}, self.db, 1, owner)["status"]
        self.assertEqual(run("create_todo", "Read notes", 2), "error")
        self.assertEqual(run("create_todo", "Read notes"), "success")
        self.assertEqual(run("delete_todo", "Read"), "ambiguous")
        self.assertEqual(run("delete_todo", "Read notes"), "success")

    def test_failed_intent_has_no_external_effect(self):
        delete, purge = Mock(), Mock()
        with patch.object(self.db, "commit", side_effect=RuntimeError), self.assertRaises(RuntimeError):
            delete_account(self.db, self.user, {"uid": "one", "auth_time": time()}, delete, purge)
        delete.assert_not_called()
        purge.assert_not_called()
        self.assertIsNone(self.user.deletion_requested_at)

    def test_final_commit_failure_retries_without_cross_user_cleanup(self):
        from sqlalchemy.orm import sessionmaker
        from app.services.user import retry_pending
        from app.integrations import account_cleanup
        for name in ["uploads/1", "uploads/2", "uploads/3", "memory/uid", "memory/other", "profiles"]:
            path = self.root / name
            path.mkdir(parents=True, exist_ok=True)
            (path / "1.png").touch()
        (self.root / "profiles/2.png").touch()
        commit = self.db.commit
        identity = Mock()

        def fail_final_commit():
            if identity.called:
                raise RuntimeError("simulated commit failure")
            commit()

        with patch.multiple(account_cleanup, UPLOAD_ROOT=self.root / "uploads",
                            PROFILE_ROOT=self.root / "profiles", USERS_PATH=self.root / "memory"), \
                patch.object(account_cleanup, "purge_vectors") as vectors:
            with patch.object(self.db, "commit", side_effect=fail_final_commit), self.assertRaises(ServiceError):
                delete_account(self.db, self.user, {"uid": "one", "auth_time": time()}, identity)
            vectors.assert_called_once_with("uid", [1, 2])
            with self.assertRaises(ServiceError):
                resolve_user(self.db, {"uid": "one"})
            self.db.close()
            retry_pending(sessionmaker(self.engine), identity)
            self.assertEqual(identity.call_count, 2)
            self.assertIsNone(self.db.get(User, 1))
        for name in ["uploads/1", "uploads/2", "memory/uid", "profiles/1.png"]:
            self.assertFalse((self.root / name).exists())
        for name in ["uploads/3/1.png", "memory/other/1.png", "profiles/2.png"]:
            self.assertTrue((self.root / name).exists())

    def test_cleanup_rejects_untrusted_paths(self):
        from app.integrations.account_cleanup import remove_directory
        (self.root / "link").symlink_to(self.root, target_is_directory=True)
        for key in ["..", ".", "../outside", "link", "/tmp"]:
            with self.assertRaises(ValueError):
                remove_directory(self.root, key)

    def test_graph_greeting_and_deleted_memory_job(self):
        import asyncio
        from app.agents.graph import run_graph
        from app.services.history import save_turn, summarize, delete_session
        providers = Mock()
        result = run_graph("hello", "uid", "JD", self.db, 1, "session", providers=providers)

        async def read():
            return [token async for token in result["stream"]]

        self.assertEqual(result["intent"], "greeting")
        self.assertEqual(asyncio.run(read()), [result["final_answer"]])
        providers.complete.assert_not_called()
        providers.memory.assert_not_called()
        for i in range(5):
            batch = save_turn(self.db, 1, None, "session", str(i), "reply", "general", 0)
        delete_session(self.db, 1, None, "session")
        summarize(self.engine, providers.complete, *batch)
        providers.complete.assert_not_called()

    def test_vector_cleanup_targets_only_owned_collections(self):
        import sys
        from app.integrations import account_cleanup
        store, memory = Mock(), Mock()
        store._collection_name.side_effect = lambda key: f"folder_{key}"
        with patch.dict(sys.modules, {"app.rag.chroma_store": store, "app.integrations.legacy_memory": memory}), \
                patch.object(account_cleanup, "delete_collection") as delete:
            account_cleanup.purge_vectors("uid", [1])
            from unittest.mock import call
            self.assertEqual(delete.call_args_list, [
                call(store._get_client(), "folder_1"),
                call(memory.get_chroma_memory_client(), "user_mem_uid")])

    def test_duplicate_scope_and_restore_conflict(self):
        from app.services.folder import InvalidRestore
        first = self.service.upload("first.txt", BytesIO(b"same content"))
        with self.assertRaises(ServiceError) as error:
            self.service.upload("renamed.txt", BytesIO(b"same content"))
        self.assertEqual(error.exception.status, 409)
        self.assertEqual(len(list(self.root.rglob("*.txt"))), 1)
        ResourceService(self.db, 1, 2, self.files).upload("other.txt", BytesIO(b"same content"))
        self.service.delete(first.id)
        replacement = self.service.upload("new.txt", BytesIO(b"same content"))
        with self.assertRaises(InvalidRestore):
            FolderService(self.db, 1).undo(Mock())
        self.assertEqual([r.id for r in self.service.list()], [replacement.id])
        self.assertIsNotNone(self.db.get(Resource, first.id).deleted_at)

    def test_cursor_and_failed_index_retry(self):
        from app.jobs.index_jobs import index_resource, recover_pending
        from sqlalchemy.orm import sessionmaker
        factory = sessionmaker(self.engine)
        url = "/folders/1/resources/"
        first, second = [self.service.upload("name.txt", BytesIO(data)).id
                         for data in (b"first content", b"second content")]
        page = self.client.get(url, params={"after_id": first, "limit": 1})
        self.assertEqual([r["id"] for r in page.json()], [second])
        self.assertEqual(self.client.get(url + "?limit=101").status_code, 422)
        index_resource(first, factory=factory, storage=self.files, indexer=Mock(side_effect=ValueError))
        self.db.expire_all()
        self.assertIsNone(self.db.get(Resource, first).indexed)
        with patch.object(resources, "index_resource") as job:
            self.assertEqual(self.client.post(f"/folders/3/resources/{first}/retry").status_code, 404)
            self.assertEqual(self.client.post(f"{url}{first}/retry").status_code, 202)
            self.assertEqual(self.client.post(f"{url}{first}/retry").status_code, 409)
            job.assert_called_once_with(first)
        self.service.delete(second)
        with patch("app.jobs.index_jobs.index_resource") as replay:
            recover_pending(factory)
            replay.assert_called_once_with(first, factory=factory)
        index = Mock(return_value=True)
        for key in (first, first, second):
            index_resource(key, factory=factory, storage=self.files, indexer=index)
        index.assert_called_once()
        self.db.expire_all()
        self.assertTrue(self.db.get(Resource, first).indexed)

    def test_legacy_digest_pass_preserves_duplicates_and_missing_files(self):
        from scripts.backfill_uploads import backfill
        from sqlalchemy.orm import sessionmaker
        paths = [self.files.store(1, "old.txt", b"same legacy data") for _ in range(2)]
        for path in [*paths, self.root / "1/missing.txt"]:
            self.db.add(Resource(folder_id=1, filename="old.txt", filepath=str(path)))
        self.db.commit()
        factory = sessionmaker(self.engine)
        self.assertEqual(backfill(factory, self.files),
                         {"updated": 1, "duplicates_preserved": 1, "unavailable": 1})
        self.assertEqual(backfill(factory, self.files), {"duplicates_preserved": 1, "unavailable": 1})
        self.assertEqual(len(self.service.list()), 3)
        self.assertTrue(all(path.is_file() for path in paths))
        with self.assertRaises(ServiceError):
            self.service.upload("new.txt", BytesIO(b"same legacy data"))
