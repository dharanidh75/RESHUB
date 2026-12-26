import sys
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

with patch("sqlalchemy.create_engine", return_value=create_engine("sqlite://")):
    from app.models import AuditLog, Base, Folder, User
    from app.db.session import get_db
    from app.agents.folder_tools import folder_tool
    from app.services.folder import FolderService
    with patch.dict(sys.modules, {"app.core.auth": SimpleNamespace(User=User, get_current_user=lambda: SimpleNamespace(id=1))}):
        from app.routers.folders import router


class FolderServiceTests(TestCase):
    def setUp(self):
        engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
        self.addCleanup(engine.dispose)
        Base.metadata.create_all(engine)
        self.db = Session(engine)
        self.addCleanup(self.db.close)
        self.service = FolderService(self.db, 1)
        self.db.add_all([Folder(id=1, name="Paper", user_id=1), Folder(id=2, name="Other", user_id=2)])
        self.db.commit()
        app = FastAPI()
        app.include_router(router)
        app.dependency_overrides[get_db] = lambda: self.db
        self.client = TestClient(app)
        self.addCleanup(self.client.close)

    def test_round_trip(self):
        created = self.client.post("/folders/", json={"name": " Test "})
        self.assertEqual(created.status_code, 201)
        self.assertEqual(created.json()["name"], "Test")
        self.assertEqual(self.client.put("/folders/1", json={"description": "A"}).json()["description"], "A")
        self.assertEqual(self.client.delete("/folders/1").status_code, 200)
        self.assertEqual(self.client.get("/folders/1").status_code, 404)
        self.assertEqual(self.client.post("/folders/undo").json()["restored_id"], 1)
        self.assertEqual(self.client.get("/folders/1/stats/").json()["folder_name"], "Paper")
        self.assertEqual(self.client.post("/folders/undo").status_code, 404)

    def test_owner(self):
        self.assertEqual(self.client.delete("/folders/2").status_code, 404)
        self.assertEqual(self.client.get("/folders/2/stats/").status_code, 404)
        self.db.get(Folder, 2).deleted_at = self.db.get(Folder, 2).created_at
        self.db.add(AuditLog(user_id=1, target_type="folder", folder_id=2, target_id=2, action="delete"))
        self.db.commit()
        self.assertEqual(self.client.post("/folders/undo").status_code, 400)
        self.assertIsNotNone(self.db.get(Folder, 2).deleted_at)

    def test_rollback(self):
        with patch.object(self.db, "commit", side_effect=RuntimeError("failed")):
            with self.assertRaises(RuntimeError):
                self.service.delete(1)
        self.assertIsNone(self.db.get(Folder, 1).deleted_at)
        self.assertEqual(self.db.query(AuditLog).count(), 0)

    def test_tools(self):
        self.assertEqual(folder_tool("navigate_folder", "paper", self.service)["folder_id"], 1)
        self.assertEqual(folder_tool("delete_folder", "Paper", self.service)["status"], "confirmation_required")
        self.assertEqual(folder_tool("delete_folder", "Pap", self.service)["status"], "not_found")
        self.assertEqual(folder_tool("archive_folder", "Paper", self.service)["status"], "success")
        self.assertTrue(self.client.get("/folders/1").json()["is_archived"])
        self.assertEqual(folder_tool("create_folder", "Review", self.service)["status"], "success")
        self.assertEqual(len(self.client.get("/folders/").json()), 2)

    def test_validation(self):
        for name in ("  ", "x" * 201):
            self.assertEqual(self.client.post("/folders/", json={"name": name}).status_code, 422)

    def test_summary_checks_and_save(self):
        from unittest.mock import Mock
        from app.models import Note
        from app.services.summary import generate_summary

        client, collection = Mock(), Mock()
        def generate():
            return generate_summary(self.db, 1, 1, collection, client.chat.completions.create, "fake")

        self.assertEqual(generate()["status"], "empty")
        client.chat.completions.create.assert_not_called()
        self.db.add(Note(title="Input", content="Evidence", folder_id=1))
        self.db.commit()
        client.chat.completions.create.return_value.choices = [
            SimpleNamespace(message=SimpleNamespace(content="Summary text"))]
        self.assertTrue(generate()["summary_saved"])
        self.assertEqual(self.db.query(Note).filter_by(content="Summary text").count(), 1)
        collection.assert_not_called()

    def test_summary_does_not_write_after_deletion(self):
        from unittest.mock import Mock
        from app.models import Note
        from app.services.folder import MissingFolder
        from app.services.summary import generate_summary

        self.db.add(Note(title="Input", content="Evidence", folder_id=1))
        self.db.commit()
        def respond(**kwargs):
            self.service.delete(1)
            return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content="Late reply"))])

        client = Mock()
        client.chat.completions.create.side_effect = respond
        with self.assertRaises(MissingFolder):
            generate_summary(self.db, 1, 1, Mock(), client.chat.completions.create, "fake")
        self.assertEqual(self.db.query(Note).count(), 1)
