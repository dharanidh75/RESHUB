from unittest import TestCase
from unittest.mock import patch
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

with patch("sqlalchemy.create_engine", return_value=create_engine("sqlite://")):
    from database import Base, ChatHistory, Feedback
    from history_service import sessions, save_turn, delete_session


class HistoryTests(TestCase):
    def setUp(self):
        engine = create_engine("sqlite://")
        self.addCleanup(engine.dispose)
        Base.metadata.create_all(engine)
        self.db = Session(engine)
        self.addCleanup(self.db.close)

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
        batches = [self.add(str(i)) for i in range(1, 12)]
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
        from database import User, get_db

        async def tokens():
            yield "hel"
            yield "lo"

        distill = Mock()
        user = SimpleNamespace(id=1, unique_id="u", username="test")
        mocks = {
            "auth": SimpleNamespace(User=User, get_current_user=lambda: user),
            "rag.chroma_store": SimpleNamespace(query_documents=Mock()),
            "agents.graph": SimpleNamespace(run_graph=lambda **kw: dict(
                intent="rag", stream=tokens(), distill=distill)),
        }
        with patch.dict(sys.modules, mocks):
            from routers.chat import router

        engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
        self.addCleanup(engine.dispose)
        Base.metadata.create_all(engine)
        app = FastAPI()
        app.include_router(router)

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
