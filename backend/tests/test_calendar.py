from datetime import datetime, timezone, timedelta
from unittest import TestCase
from unittest.mock import patch, Mock
from types import SimpleNamespace
from uuid import uuid4
import json
import io

from fastapi import FastAPI
from fastapi.testclient import TestClient
from pypdf import PdfReader
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

with patch("sqlalchemy.create_engine", return_value=create_engine("sqlite://")):
    from app.models import Base, User, Folder, Task, TaskSlot
    from app.schemas.calendar import Booking, Window
    from app.services.calendar import CalendarService, allocate
    from app.core.api_errors import register_errors
    from app.core.errors import ServiceError
    from app.routers import calendar_router
    from app.services.item import ItemService
    from app.services.plan import PlanService
    from app.schemas.plan import Advance, Proposal


class CalendarTests(TestCase):
    def setUp(self):
        engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
        self.addCleanup(engine.dispose)
        Base.metadata.create_all(engine)
        self.db = Session(engine)
        self.addCleanup(self.db.close)
        self.db.add_all([User(id=i, username=str(i), email=f"{i}@example.org") for i in (1, 2)])
        for i in (1, 2, 3):
            self.db.add(Folder(id=i, name=str(i), user_id=2 if i == 3 else 1))
            self.db.add(Task(id=i, text=f"task {i}", folder_id=i))
        self.db.commit()
        self.service = CalendarService(self.db, 1)
        self.data = dict(start="2027-01-31T10:00", zone="Asia/Kolkata", minutes=30, reminder=10)
        self.begin = datetime(2027, 1, 31, 4, 30, tzinfo=timezone.utc)
        self.end = self.begin + timedelta(days=1)
        app = FastAPI()
        register_errors(app)
        app.include_router(calendar_router.router)
        app.dependency_overrides[calendar_router.calendar] = lambda: self.service
        self.api = TestClient(app)
        self.addCleanup(self.api.close)
        self.path = "/folders/1/tasks/1/schedule"

    def test_http_isolation_and_legacy_update(self):
        self.assertEqual(self.api.put(self.path, json=self.data).status_code, 200)
        self.assertEqual(self.api.put("/folders/3/tasks/3/schedule", json=self.data).status_code, 404)
        self.assertEqual(self.api.delete("/folders/1/tasks/3/schedule").status_code, 404)
        rows = self.api.get("/calendar/", params={"start": self.begin.isoformat(), "end": self.end.isoformat()}).json()
        self.assertEqual(rows[0]["start"], "2027-01-31T04:30:00Z")
        self.assertEqual(rows[0]["end"], "2027-01-31T05:00:00Z")
        self.assertEqual(CalendarService(self.db, 2).events(self.begin, self.end), [])
        item = self.db.get(Task, 1)
        ItemService(self.db, 1, Task).update_one(item, {"deadline": None})
        self.assertIsNone(self.db.get(TaskSlot, 1))

    def test_repeated_month_end_and_reschedule(self):
        ids = self.service.book(1, 1, Booking(**self.data, repeat="monthly", count=3))["task_ids"]
        self.assertEqual([self.db.get(TaskSlot, i).starts_at.day for i in ids], [31, 28, 31])
        self.service.book(1, 1, Booking(**{**self.data, "start": "2027-01-31T11:15"}))
        self.assertEqual(self.db.get(TaskSlot, 1).starts_at.hour, 5)
        self.assertEqual(self.api.delete(self.path).status_code, 200)
        self.assertEqual(self.db.query(TaskSlot).count(), 2)
        self.assertIsNone(self.db.get(Task, 1).deadline)

    def test_dst_dates(self):
        for local in ("2027-03-14T02:30", "2027-11-07T01:30"):
            response = self.api.put(self.path, json={**self.data, "zone": "America/New_York", "start": local})
            self.assertEqual(response.status_code, 422)
        ids = self.service.book(1, 1, Booking(start="2027-03-07T09:00", zone="America/New_York",
                                            minutes=50, repeat="weekly", count=2))["task_ids"]
        self.assertEqual([self.db.get(TaskSlot, i).starts_at.hour for i in ids], [14, 13])

    def test_collision_on_last_occurrence_rolls_back(self):
        self.service.book(2, 2, Booking(**{**self.data, "start": "2027-02-02T10:15"}))
        with self.assertRaises(ServiceError) as exc:
            self.service.book(1, 1, Booking(**self.data, repeat="daily", count=3))
        self.assertEqual(exc.exception.status, 409)
        self.assertEqual(self.db.query(Task).count(), 3)
        self.assertIsNone(self.db.get(Task, 1).deadline)

    def test_reminder_window_and_soft_deletion(self):
        self.service.book(1, 1, Booking(**self.data))
        for minutes, n in [(-11, 0), (-10, 1), (29, 1), (30, 0)]:
            self.assertEqual(len(self.service.events(self.begin+timedelta(minutes=minutes),
                                                     self.end, reminders=True)), n)
        self.db.get(Task, 1).completed = True
        self.db.commit()
        self.assertEqual(self.service.events(self.begin, self.end, reminders=True), [])
        self.db.get(Folder, 1).deleted_at = datetime(2027, 1, 1)
        self.db.commit()
        self.assertEqual(self.service.events(self.begin, self.end), [])

    def test_balance_and_capacity(self):
        window = Window(**self.data, days=2, window_minutes=60)
        start = self.begin.replace(tzinfo=None)
        self.assertEqual(allocate(window, [1], [(start, start+timedelta(minutes=30))]), [start+timedelta(days=1)])
        with self.assertRaises(ServiceError):
            allocate(window, [3, 1], [])

    def test_100_tasks_and_pdf(self):
        steps = [{"tool": "tasks", "items": [f"Day {i} task {j}" for j in range(10)]} for i in range(10)]
        steps.append({"tool": "pdf"})
        message = SimpleNamespace(content=json.dumps({"steps": steps}))
        complete = Mock(return_value=SimpleNamespace(choices=[SimpleNamespace(message=message)]))
        service = PlanService(self.db, 1, complete)
        body = Proposal(request_id=uuid4(), folder_id=1, goal="10 tasks per day for 10 days",
                        schedule=Window(**self.data, days=10, window_minutes=360))
        plan = service.propose(body)
        self.assertEqual(plan["steps"][-2]["tool"], "schedule")
        self.assertEqual(service.propose(body), plan)
        for i in range(12):
            state = service.advance(plan["id"], Advance(step=i, confirm=i == 0))
            self.assertEqual(state["position"], i+1, state["failure"])
        self.assertEqual(self.db.query(TaskSlot).count(), 100)
        self.assertEqual(len(self.service.events(self.begin, self.end)), 10)
        pdf = PdfReader(io.BytesIO(service.download(plan["id"])))
        self.assertIn("Asia/Kolkata", "".join(p.extract_text() for p in pdf.pages))
        complete.assert_called_once()

    def test_conflict_after_preview_preserves_confirmed_times(self):
        message = SimpleNamespace(content=json.dumps({"steps": [{"tool":"tasks","items":["Plan"]}]}))
        service = PlanService(self.db, 1, Mock(return_value=SimpleNamespace(choices=[SimpleNamespace(message=message)])))
        body = Proposal(request_id=uuid4(), folder_id=1, goal="Make a task",
                        schedule=Window(**self.data, days=1, window_minutes=60))
        draft = service.propose(body)
        self.service.book(2, 2, Booking(**self.data))
        service.advance(draft["id"], Advance(step=0, confirm=True))
        self.assertEqual(service.advance(draft["id"], Advance(step=1))["state"], "failed")
        self.assertEqual(self.db.query(TaskSlot).count(), 1)
        self.service.clear(2, 2)
        self.assertEqual(service.advance(draft["id"], Advance(step=1))["state"], "done")
        self.assertEqual(self.db.query(TaskSlot).one().starts_at, self.begin.replace(tzinfo=None))
