from unittest import TestCase
from unittest.mock import patch, Mock
from types import SimpleNamespace
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

with patch("sqlalchemy.create_engine", return_value=create_engine("sqlite://")):
    from app.models import Base, ChatHistory, Feedback, User
    from app.services.history import sessions, save_turn, delete_session, summarize, memory, change, context_messages


class HistoryTests(TestCase):
    def setUp(self):
        engine = create_engine("sqlite://")
        self.addCleanup(engine.dispose)
        Base.metadata.create_all(engine)
        self.db = Session(engine)
        self.addCleanup(self.db.close)
        self.db.add(User(id=1, username="tester", email="tester@example.org"))
        self.db.commit()

    def add(self, question, sid="a", user=1, folder=None):
        return save_turn(self.db, user, folder, sid, question, "reply", "rag", 2)

    def test_summary_and_detail(self):
        self.add("first")
        self.add("second", "b")
        self.add("third")
        self.add("private", user=2)
        self.add("folder", folder=9)
        rows = sessions(self.db, 1, None, True)
        self.assertEqual([r["session_title"] for r in rows], ["first", "second"])
        self.assertNotIn("messages", rows[0])
        detail = sessions(self.db, 1, None, session_id="a")
        self.assertEqual([r["text"] for r in detail[0]["messages"]],
                         ["first", "reply", "third", "reply"])

    def test_batches(self):
        batches = []
        for i in range(1, 12):
            batch = self.add(str(i))
            batches.append(batch)
            if batch:
                summarize(self.db.get_bind(), self.provider(), *batch)
        self.assertEqual([i for i, b in enumerate(batches, 1) if b], [5, 10])
        self.assertEqual([m["content"] for m in batches[9][0][::2]], list(map(str, range(6, 11))))

    def test_delete_feedback(self):
        self.add("first")
        self.add("other", folder=9)
        self.db.add(Feedback(user_id=1, message_id=1, rating="up"))
        self.db.commit()
        delete_session(self.db, 1, None, "a")
        self.assertEqual(self.db.query(Feedback).count(), 0)
        self.assertEqual(self.db.query(ChatHistory).count(), 2)
        self.assertEqual(len(sessions(self.db, 1, 9)), 1)

    def test_stream_schedules_after_fifth_commit(self):
        import sys
        from types import SimpleNamespace
        from unittest.mock import Mock
        from sqlalchemy.pool import StaticPool
        from fastapi import FastAPI
        from fastapi.testclient import TestClient
        from app.models import User
        from app.db.session import get_db

        async def tokens():
            yield "hel"
            yield "lo"

        distill = self.provider()
        user = SimpleNamespace(id=1, unique_id="u", username="test")
        mocks = {
            "app.core.auth": SimpleNamespace(User=User, get_current_user=lambda: user),
            "app.rag.chroma_store": SimpleNamespace(query_documents=Mock()),
            "app.agents.graph": SimpleNamespace(run_graph=lambda **kw: dict(
                intent="rag", stream=tokens(), distill=distill)),
        }
        with patch.dict(sys.modules, mocks):
            from app.routers.chat import router

        engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
        self.addCleanup(engine.dispose)
        Base.metadata.create_all(engine)
        app = FastAPI()
        app.include_router(router)
        with Session(engine) as initial:
            initial.add(User(id=1, username="tester", email="tester@example.org"))
            initial.commit()

        def db_override():
            with Session(engine) as db:
                yield db

        app.dependency_overrides[get_db] = db_override
        with TestClient(app) as client:
            for i in range(6):
                response = client.post("/chat/global/", json={"message": str(i), "session_id": "a"})
                self.assertIn('"answer": "hello"', response.text)
                self.assertIn('"saved": true', response.text)
                self.assertEqual(distill.call_count, int(i >= 4))
        with Session(engine) as db:
            self.assertEqual(db.query(ChatHistory).count(), 12)

    def provider(self):
        message = SimpleNamespace(content='{"summary":"Research plan"}')
        return Mock(return_value=SimpleNamespace(choices=[SimpleNamespace(message=message)]))

    def test_claim_retry_and_clear(self):
        engine = self.db.get_bind()
        for i in range(5):
            batch = self.add(str(i))
        self.assertIsNone(self.add("six"))
        summarize(engine, Mock(side_effect=TimeoutError), *batch)
        retry = self.add("seven")
        self.assertEqual(retry[0], batch[0])
        complete = self.provider()
        summarize(engine, complete, *retry)
        summarize(engine, complete, *retry)
        complete.assert_called_once()
        self.assertEqual(memory(self.db, 1, None, "a"), "Research plan")
        self.assertEqual(memory(self.db, 1, 1, "a"), "")
        self.assertEqual(memory(self.db, 2, None, "a"), "")
        change(self.db, (1, None, "a"))
        self.assertFalse(memory(self.db, 1, None, "a"))
        self.assertEqual(len(sessions(self.db, 1, None)[0]["messages"]), 14)

    def test_paging_search_and_context(self):
        self.add("one")
        self.add("two", "b")
        change(self.db, (1, None, "a"), "Project 100%")
        page = sessions(self.db, 1, None, True, limit=1)
        self.assertEqual(page[0]["session_id"], "b")
        self.assertEqual(sessions(self.db, 1, None, True, before=page[0]["cursor"], q="%")[0]
                         ["session_title"], "Project 100%")
        self.add("தமிழ்" * 500)
        ctx = context_messages(self.db, 1, None, "a", budget=100)
        self.assertLessEqual(sum(len(m["content"].encode())+8 for m in ctx), 100)

    def test_clear_while_summary_is_running(self):
        for i in range(5):
            batch = self.add(str(i))
        def delayed(**kw):
            change(self.db, (1, None, "a"))
            return self.provider()()
        summarize(self.db.get_bind(), delayed, *batch)
        self.assertFalse(memory(self.db, 1, None, "a"))

    def test_populated_upgrade_and_downgrade(self):
        import os
        from pathlib import Path
        from tempfile import TemporaryDirectory
        import subprocess
        import sys
        with TemporaryDirectory() as root:
            url = f"sqlite:///{Path(root) / 'chat.db'}"
            engine = create_engine(url)
            Base.metadata.create_all(engine)

            def migrate(*args):
                result = subprocess.run([sys.executable, "-B", "-m", "alembic", *args],
                                        cwd=Path(__file__).resolve().parents[1],
                                        env={**os.environ, "DATABASE_URL": url},
                                        capture_output=True, text=True, timeout=30)
                self.assertEqual(result.returncode, 0, result.stderr)
            migrate("upgrade", "head")
            migrate("downgrade", "0002_storage")
            with Session(engine) as db:
                for folder in (None, 3):
                    for role in ("user", "assistant"):
                        db.add(ChatHistory(user_id=1, folder_id=folder, role=role, text=role,
                                           session_id="shared", session_title="legacy"))
                db.add(Feedback(user_id=1, message_id=1, rating="up"))
                db.commit()
            migrate("upgrade", "head")
            with Session(engine) as db:
                for folder in (None, 3):
                    self.assertEqual(len(sessions(db, 1, folder)[0]["messages"]), 2)
                change(db, (1, None, "shared"), "edited")
            migrate("downgrade", "0002_storage")
            with Session(engine) as db:
                self.assertEqual(db.get(ChatHistory, 1).session_title, "edited")
                self.assertEqual(db.query(ChatHistory).count(), 4)
                self.assertEqual(db.query(Feedback).count(), 1)
            engine.dispose()

    def test_http_owner_and_validation(self):
        from fastapi import FastAPI
        from fastapi.testclient import TestClient
        from sqlalchemy.pool import StaticPool
        from app.models import Folder
        from app.db.session import get_db
        from app.routers import history
        from app.core.api_errors import register_errors
        engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
        self.addCleanup(engine.dispose)
        Base.metadata.create_all(engine)
        app = FastAPI()
        register_errors(app)
        app.include_router(history.router)
        with Session(engine) as db, TestClient(app) as client:
            app.dependency_overrides[get_db] = lambda: db
            app.dependency_overrides[history.get_current_user] = lambda: SimpleNamespace(id=1)
            db.add(Folder(id=9, name="private", user_id=2))
            for user, folder in [(1, None), (2, 9)]:
                save_turn(db, user, folder, "s", "question", "answer", "general", 0)
            url = "/conversations/s"
            self.assertEqual(client.patch(url, json={"title": " "}).status_code, 422)
            self.assertEqual(client.patch(url, json={"title": " Test "}).json()["session_title"], "Test")
            self.assertEqual(client.get(url + "/memory?folder_id=9").status_code, 404)
            self.assertEqual(client.delete(url + "/memory?folder_id=9").status_code, 404)
            self.assertEqual(client.delete(url + "/memory").status_code, 200)
            self.assertEqual(client.get("/history/global/?limit=101").status_code, 422)
            self.assertEqual(len(client.get("/history/global/?q=test&summaries=true").json()), 1)
