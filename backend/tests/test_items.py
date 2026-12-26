import unittest
from types import SimpleNamespace
from unittest.mock import patch
import sys

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

with patch("sqlalchemy.create_engine", return_value=create_engine("sqlite://")):
    from app.models import Base, Folder, Task, AuditLog, User
    from app.db.session import get_db
    from app.services.item import ItemService, transaction
    with patch.dict(sys.modules, {"app.core.auth": SimpleNamespace(User=User, get_current_user=lambda: SimpleNamespace(id=1))}):
        from app.routers import notes, tasks


class ItemTests(unittest.TestCase):
    def setUp(self):
        engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
        self.addCleanup(engine.dispose)
        Base.metadata.create_all(engine)
        self.db = Session(engine)
        self.addCleanup(self.db.close)
        self.db.add_all([Folder(id=i, name="test", user_id=i) for i in (1, 2)])
        self.db.commit()
        app = FastAPI()
        app.dependency_overrides[get_db] = lambda: self.db
        app.include_router(notes.router)
        app.include_router(tasks.router)
        self.client = TestClient(app)
        self.addCleanup(self.client.close)

    def test_notes(self):
        url = "/folders/1/notes/"
        self.assertEqual(self.client.get("/folders/2/notes/").status_code, 404)
        res = self.client.post(url, json={"title": "Draft"})
        self.assertEqual(res.status_code, 201)
        path = url + str(res.json()["id"])
        self.assertEqual(self.client.put(path, json={"content": "abc"}).json()["title"], "Draft")
        self.assertEqual(self.client.get(path).json()["content"], "abc")
        self.assertEqual(self.client.delete(path).status_code, 200)
        self.assertEqual(self.client.get(path).status_code, 404)
        self.assertEqual(self.db.query(AuditLog).one().payload_snapshot, {"title": "Draft"})

    def test_tasks(self):
        url = "/folders/1/tasks/"
        res = self.client.post(url, json={"text": "read", "deadline": "2027-01-01T12:00:00"})
        path = url + str(res.json()["id"])
        self.assertTrue(self.client.put(path, json={"completed": True}).json()["deadline"])
        self.assertIsNone(self.client.put(path, json={"deadline": None}).json()["deadline"])
        self.assertEqual(self.client.delete(path).status_code, 200)
        self.assertEqual(self.client.get(url).json(), [])

    def test_match(self):
        svc = ItemService(self.db, 1, Task)
        with transaction(self.db):
            for text in ("Read", "Read chapter", "Read notes"):
                svc.create(text=text)
        self.assertEqual(len(svc.named_matches("rea")), 2)
        self.assertEqual(svc.named_matches("READ")[0].text, "Read")
        self.assertFalse(svc.named_matches("%"))
        self.assertFalse(svc.named_matches(" "))

    def test_rollback(self):
        svc = ItemService(self.db, 1, Task)
        with transaction(self.db):
            item = svc.create(text="keep")
        with self.assertRaises(RuntimeError), transaction(self.db):
            svc.delete(item, 1)
            self.db.flush()
            raise RuntimeError("abort")
        self.assertEqual(len(svc.list_items()), 1)
        self.assertEqual(self.db.query(AuditLog).count(), 0)
