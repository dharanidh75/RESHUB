"""Offline integration checks with isolated SQL and vector storage."""
import asyncio
import json
from functools import partial
from app.services.chat import events
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch
from uuid import uuid4

from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool
from firebase_admin import auth
from groq import Groq

with patch("sqlalchemy.create_engine", return_value=create_engine("sqlite://")):
    from app.models import Base, User, Folder, Task, Note
    from app.agents.graph import run_graph
    from app.services.action import create_batch
    from app.integrations.account_cleanup import delete_identity, delete_collection
    from app.rag.retrieval import retrieve_passages


class IntegrationTests(TestCase):
    def setUp(self):
        engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
        self.addCleanup(engine.dispose)
        Base.metadata.create_all(engine)
        self.db = Session(engine)
        self.addCleanup(self.db.close)
        self.db.add_all([User(id=i, username=str(i), email=f"{i}@example.org") for i in (1, 2)])
        self.db.commit()

    @staticmethod
    def response(tool, **args):
        call = SimpleNamespace(function=SimpleNamespace(name=tool, arguments=json.dumps(args)))
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(tool_calls=[call]))])

    def test_sidebar_replans_single_call_before_writing(self):
        provider = Mock()
        provider.complete.side_effect = [
            self.response("create_folder", folder_name="chutney"),
            self.response("create_batch", actions=[
                {"kind": "create_folder", "name": "chutney"},
                {"kind": "create_todo", "name": "vada"},
            ]),
        ]
        body = SimpleNamespace(session_id=None, message=(
            "hey man, create an folder named chutney and create an todo "
            "inside that folder named as vada"))

        async def stream():
            return [event async for event in events(
                self.db.get_bind(), partial(run_graph, providers=provider),
                {"unique_id": "u", "username": "JD", "id": 1}, None, body, Mock())]

        metadata = asyncio.run(stream())[-1]
        self.assertEqual(metadata["intent"], "workspace_batch")
        self.assertTrue(metadata["saved"])
        self.assertEqual(provider.complete.call_count, 2)
        tools = provider.complete.call_args.kwargs["tools"]
        self.assertEqual([t["function"]["name"] for t in tools], ["create_batch"])
        folder = self.db.query(Folder).one()
        task = self.db.query(Task).one()
        self.assertEqual((folder.name, task.text, task.folder_id), ("chutney", "vada", folder.id))

    def test_file_inventory_from_chat(self):
        from datetime import datetime, timezone
        from app.models import Resource
        from app.agents.classifier import asks_for_inventory
        self.db.add_all([Folder(id=7, user_id=1, name="Research"),
                         Folder(id=8, user_id=2, name="Private")])
        for name in ("attention.pdf", "LangChain.pdf", "lg-1.pdf", "removed.pdf", "other.pdf"):
            self.db.add(Resource(filename=name, filepath="test", indexed=name != "lg-1.pdf",
                                 folder_id=8 if name == "other.pdf" else 7,
                                 deleted_at=datetime.now(timezone.utc) if name == "removed.pdf" else None))
        self.db.commit()
        provider = Mock()
        for message in ("what re the file's you have mate??",
                        "i’ve uploaded 3 files and each of them are indexed man..",
                        "How many files are there in this folder?", "List my documents"):
            result = run_graph(message, "u", "JD", self.db, 1, "s", folder_id=7, providers=provider)
            answer = result["final_answer"]
            self.assertIn("Files in this project: 3 · Indexed: 2", answer)
            for name in ("attention.pdf", "LangChain.pdf", "lg-1.pdf"):
                self.assertIn(name, answer)
            self.assertIn("lg-1.pdf — Not indexed", answer)
            self.assertNotIn("removed.pdf", answer)
            self.assertNotIn("other.pdf", answer)
        provider.complete.assert_not_called()
        provider.retrieve.assert_not_called()
        for question in ("What do my files say about transformers?", "Summarize the files",
                         "List files and create a task", "Which files mention attention?"):
            self.assertFalse(asks_for_inventory(question))

    def test_compare_all_papers_from_chat(self):
        from app.models import Resource
        from app.agents.classifier import project_summary_mode

        self.assertIsNone(project_summary_mode("Compare attention.pdf and lg-1.pdf"))
        self.assertIsNone(project_summary_mode("What do these papers say about embeddings?"))
        self.db.add(Folder(id=7, user_id=1, name="Research"))
        self.db.add(Note(folder_id=7, title="Unrelated", content="private draft"))
        names = ["lg-1.pdf", "attention.pdf", "LangChain.pdf"]
        for key, name in enumerate(names, 1):
            self.db.add(Resource(id=key, folder_id=7, filename=name, filepath=name, indexed=True))
        self.db.commit()
        provider = Mock()

        def chunks(where, limit, include):
            key, = where["resource_id"]["$in"]
            return {"documents": [f"Study {key} uses method {key}."] * limit,
                    "metadatas": [{"resource_id": key, "chunk": i} for i in range(limit)]}

        provider.collection.return_value.get.side_effect = chunks
        findings = [{"source": i, "text": f"Method {key}", "quote": f"Study {key} uses method {key}."}
                    for i, key in enumerate([3, 2, 1], 1)]
        def ask(items):
            content = json.dumps({"sections": [{"heading": "Methods", "findings": items}]})
            provider.complete.return_value.choices = [SimpleNamespace(message=SimpleNamespace(content=content))]
            result = run_graph("Compare all uploaded research papers", "u", "JD", self.db,
                               1, "s", folder_id=7, providers=provider)
            return result["final_answer"]

        answer = ask(findings)
        provider.complete.assert_called_once()
        provider.retrieve.assert_not_called()
        self.assertNotIn("private draft", str(provider.complete.call_args))
        self.assertIn("Methods", answer)
        for name in names:
            self.assertIn(name, answer)
        incomplete = ask(findings[:1])
        self.assertIn("Source excerpts", incomplete)
        for name in names:
            self.assertIn(name, incomplete)
        provider.collection.return_value.get.side_effect = lambda **kw: {}
        self.assertIn("no searchable text", ask(findings))
        self.assertEqual(provider.complete.call_count, 2)

    def test_project_summary_from_chat(self):
        from app.models import Resource
        from app.agents.classifier import project_summary_mode

        self.assertEqual(project_summary_mode("Generate a quick summary."), "quick")
        self.assertIsNone(project_summary_mode("Summarize just attention.pdf"))
        self.assertIsNone(project_summary_mode("Do not generate a summary"))
        self.db.add(Folder(id=1, user_id=1, name="Research"))
        for key in range(1, 4):
            self.db.add(Resource(id=key, folder_id=1, filename=f"{key}.pdf",
                                 filepath="example", indexed=True))
        self.db.commit()
        provider = Mock()

        def chunks(where, limit, include):
            key, = where["resource_id"]["$in"]
            count = limit if key == 3 else 1
            return {"documents": [f"Evidence {key}"] * count,
                    "metadatas": [{"resource_id": key, "chunk": i} for i in range(count)]}

        provider.collection.return_value.get.side_effect = chunks
        content = json.dumps({"sections": [{"heading": "Results", "findings": [
            {"text": "Finding", "source": index, "quote": f"Evidence {key}"}
            for index, key in [(1, 3), (9, 2), (10, 1)]]}]})
        provider.complete.return_value.choices = [SimpleNamespace(message=SimpleNamespace(content=content))]
        body = SimpleNamespace(session_id=None, message=(
            "iv'e uploaded 3 files, you are asked to give a summary on them"))

        async def stream():
            return [event async for event in events(
                self.db.get_bind(), partial(run_graph, providers=provider),
                {"unique_id": "u", "username": "JD", "id": 1}, 1, body, Mock())]

        metadata = asyncio.run(stream())[-1]
        self.assertTrue(metadata["saved"])
        self.assertTrue(metadata["summary_saved"])
        self.assertEqual(provider.complete.call_count, 1)
        self.assertEqual(provider.collection.return_value.get.call_count, 3)
        note = self.db.query(Note).one()
        for key in range(1, 4):
            self.assertIn(f"{key}.pdf", note.content)

        body.message = "iv'e uploaded some files in this folder, just read them and give me a quick summary on them"
        provider.complete.return_value.choices[0].message.content = "invalid JSON"
        metadata = asyncio.run(stream())[-1]
        self.assertTrue(metadata["summary_saved"])
        self.assertIn("Source excerpts", metadata["answer"])
        for key in range(1, 4):
            self.assertIn(f"{key}.pdf", metadata["answer"])
            self.assertIn(f"Evidence {key}", metadata["answer"])
        self.assertNotIn("invalid JSON", metadata["answer"])
        self.assertNotIn("tools", provider.complete.call_args.kwargs)

    def test_json_provider_rejection(self):
        import httpx
        from groq import BadRequestError
        from app.integrations.providers import completion

        response = httpx.Response(400, request=httpx.Request("POST", "https://example.org"))
        failure = BadRequestError("unsupported response_format", response=response, body={})
        with patch("groq.Groq") as client:
            create = client.return_value.__enter__.return_value.chat.completions.create
            create.side_effect = [failure, "retry"]
            self.assertEqual(completion(response_format={"type": "json_object"}), "retry")
            self.assertNotIn("response_format", create.call_args.kwargs)
            create.side_effect = failure
            with self.assertRaises(BadRequestError):
                completion(tools=[])
            self.assertEqual(create.call_count, 3)

    def test_named_folder_and_todo(self):
        provider = Mock()
        provider.complete.return_value = self.response("create_batch", actions=[
            {"kind": "create_folder", "name": "Dh"},
            {"kind": "create_todo", "name": "vada"},
        ])
        result = run_graph("create an folder named Dh and create an to-do in that as vada",
                           "u", "JD", self.db, 1, "s", providers=provider)
        provider.complete.assert_called_once()
        folder = self.db.query(Folder).one()
        task = self.db.query(Task).one()
        self.assertEqual((folder.name, folder.user_id), ("Dh", 1))
        self.assertEqual((task.text, task.folder_id), ("vada", folder.id))
        self.assertEqual(result["agent_result"]["folder_id"], folder.id)

    def test_partial_folder_call_does_not_write(self):
        call = SimpleNamespace(function=SimpleNamespace(
            name="create_folder", arguments='{"folder_name":"Lab work"}'))
        provider = Mock()
        provider.complete.return_value.choices = [SimpleNamespace(message=SimpleNamespace(tool_calls=[call]))]
        run_graph("Create a folder named Lab work and add a task to collect samples",
                  "u", "JD", self.db, 1, "s", providers=provider)
        self.assertEqual(self.db.query(Folder).count(), 0)
        self.assertEqual(self.db.query(Task).count(), 0)

    def test_folder_and_ten_tasks(self):
        def call(name, **kwargs):
            return SimpleNamespace(function=SimpleNamespace(name=name, arguments=json.dumps(kwargs)))
        calls = [call("create_folder", folder_name="Study")]
        calls.extend(call("create_todo", todo_name=f"Day {i}") for i in range(1, 11))
        calls.append(call("create_note", note_title="Progress"))
        provider = Mock()
        provider.complete.return_value.choices = [SimpleNamespace(message=SimpleNamespace(tool_calls=calls))]
        result = run_graph("Create Study with ten daily tasks and a progress note", "u", "JD",
                           self.db, 1, "s", providers=provider)
        self.assertEqual(result["agent_result"]["status"], "success")
        self.assertEqual(self.db.query(Task).count(), 10)
        self.assertEqual(self.db.query(Note).count(), 1)
        self.assertEqual(self.db.query(Folder).one().user_id, 1)
        provider.retrieve.assert_not_called()

    def test_atomic_failure_and_scope(self):
        actions = [{"kind": "create_folder", "name": "Project"},
                   {"kind": "create_todo", "name": "First"},
                   {"kind": "create_todo", "name": "Second"}]
        with patch.object(self.db, "commit", side_effect=RuntimeError), self.assertRaises(RuntimeError):
            create_batch(self.db, 1, None, {"actions": actions})
        self.assertEqual(self.db.query(Folder).count(), 0)
        self.db.add(Folder(id=4, name="Private", user_id=2))
        self.db.commit()
        self.assertEqual(create_batch(self.db, 1, 4, {"actions": actions[1:]})["status"], "error")
        self.assertEqual(self.db.query(Task).count(), 0)

    def test_real_chroma_scope_and_cleanup(self):
        import chromadb
        client = chromadb.EphemeralClient(settings=chromadb.Settings(anonymized_telemetry=False))
        name = f"test_{uuid4().hex}"
        store = client.create_collection(name, embedding_function=None)
        self.addCleanup(delete_collection, client, name)
        store.add(ids=["active", "deleted"], documents=["active file", "hidden file"],
                  embeddings=[[1., 0.], [0., 1.]], metadatas=[{"resource_id": 1}, {"resource_id": 2}])
        rows = retrieve_passages(store, lambda _: [[0., 1.]], "file", 2, where={"resource_id": {"$in": [1]}})
        self.assertEqual([p.key for p in rows], ["active"])
        delete_collection(client, name)
        self.assertNotIn(name, [c.name for c in client.list_collections()])

    def test_provider_clients_offline(self):
        with Groq(api_key="offline-test-only"):
            pass
        with patch.object(auth, "delete_user", side_effect=auth.UserNotFoundError("already removed")):
            delete_identity("test-account")

    def test_chroma_fastembed_array_contract(self):
        import chromadb
        import numpy as np
        from app.rag import chroma_store as store
        client = chromadb.EphemeralClient(settings=chromadb.Settings(anonymized_telemetry=False))
        folder_id = uuid4().int
        self.addCleanup(delete_collection, client, f"folder_{folder_id}")
        store.get_embedding_fn.cache_clear()
        self.addCleanup(store.get_embedding_fn.cache_clear)
        with patch("fastembed.TextEmbedding") as model, patch.object(store, "_get_client", return_value=client):
            model.return_value.embed.side_effect = lambda texts: [
                np.array([1., 0.], dtype=np.float32) for _ in texts]
            store.add_documents(folder_id, ["sample query"], [dict(resource_id=2, source="test", chunk=0)],
                                ["r2_c0"])
            results = store.query_documents(folder_id, "synonym", resource_ids=[2])
            self.assertEqual(results, ["[test, chunk 1] sample query"])
            self.assertEqual(model.return_value.embed.call_count, 2)
