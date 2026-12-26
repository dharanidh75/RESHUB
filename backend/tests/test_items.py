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
        from app.core.api_errors import register_errors
        app = FastAPI()
        register_errors(app)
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

    def test_retry_identity(self):
        from uuid import uuid4
        url = "/folders/1/tasks/"
        headers = {"Idempotency-Key": str(uuid4())}
        def post(text):
            return self.client.post(url, json={"text": text}, headers=headers)
        first = post("Read")
        self.assertEqual(first.status_code, 201)
        self.assertEqual(post("Read").json(), first.json())
        self.assertEqual(post("Write").status_code, 409)
        self.assertEqual(self.client.post("/folders/2/tasks/", json={"text": "Read"},
                                         headers=headers).status_code, 404)
        self.assertEqual(self.client.delete(url + str(first.json()["id"])).status_code, 200)
        self.assertEqual(post("Read").status_code, 409)
        self.assertEqual(self.db.query(Task).count(), 1)
        headers["Idempotency-Key"] = str(uuid4())
        self.assertEqual(post("Read").status_code, 201)
        headers["Idempotency-Key"] = "invalid"
        self.assertEqual(post("Read").status_code, 422)

    def test_tasks(self):
        url = "/folders/1/tasks/"
        res = self.client.post(url, json={"text": "read", "deadline": "2027-01-01T12:00:00"})
        path = url + str(res.json()["id"])
        self.assertTrue(self.client.put(path, json={"completed": True}).json()["deadline"])
        self.assertIsNone(self.client.put(path, json={"deadline": None}).json()["deadline"])
        self.assertEqual(self.client.delete(path).status_code, 200)
        self.assertEqual(self.client.get(url).json(), [])

    def test_validation_privacy_and_read_budget(self):
        from sqlalchemy import event
        url = "/folders/1/tasks/"
        response = self.client.post(url, json={"text": "private"*100})
        self.assertEqual(response.status_code, 422)
        self.assertNotIn("private", response.text)
        self.assertIn("no-store", response.headers["cache-control"])
        self.assertEqual(response.headers["x-content-type-options"], "nosniff")
        self.db.add_all(Task(folder_id=1, text=str(i)) for i in range(50))
        self.db.commit()
        queries = []
        event.listen(self.db.get_bind(), "before_cursor_execute",
                     lambda conn, cursor, sql, params, ctx, many: queries.append(sql))
        response = self.client.get(url)
        self.assertEqual(len(response.json()), 50)
        self.assertEqual(len(queries), 2)
        self.assertNotIn("request_digest", queries[-1])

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
