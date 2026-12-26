import io
import json
from types import SimpleNamespace as Obj
from unittest import TestCase
from unittest.mock import Mock, patch
from uuid import uuid4

from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import ValidationError
from pypdf import PdfReader
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

with patch("sqlalchemy.create_engine", return_value=create_engine("sqlite://")):
    from app.models import Base, User, Task, Folder, AgentPlan, Note
    from app.services.plan import PlanService
    from app.schemas.plan import Advance, Plan, Proposal
    from app.core.api_errors import register_errors
    from app.core.errors import ServiceError
    from app.routers import plans


def reply(steps):
    return Obj(choices=[Obj(message=Obj(content=json.dumps({"steps": steps})))])


class PlanTests(TestCase):
    def setUp(self):
        engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
        self.addCleanup(engine.dispose)
        Base.metadata.create_all(engine)
        self.db = Session(engine)
        self.addCleanup(self.db.close)
        self.db.add_all([User(id=i, username=str(i), email=f"{i}@example.org") for i in (1, 2)])
        self.db.commit()
        self.steps = [{"tool": "folder", "name": "Study"},
                      {"tool": "note", "title": "Plan", "content": "Practice daily."},
                      {"tool": "tasks", "items": ["Read", "Review"]}, {"tool": "pdf"}]
        self.llm = Mock(return_value=reply(self.steps))
        self.service = PlanService(self.db, 1, self.llm)
        self.body = Proposal(request_id=uuid4(), goal="Create a project and study plan")

    def test_http_hundred_tasks_and_pdf(self):
        self.llm.return_value = reply(self.steps[:2] + [
            {"tool": "tasks", "items": [f"Day {i} exercise {j}" for j in range(1, 11)]}
            for i in range(1, 11)] + self.steps[-1:])
        self.body.goal = "Create a 10-day plan with 10 tasks per day and a PDF"
        app = FastAPI()
        register_errors(app)
        app.include_router(plans.router)
        app.dependency_overrides[plans.service] = lambda: self.service
        with TestClient(app) as api:
            draft = api.post("/plans/", json=self.body.model_dump(mode="json")).json()
            url = "/plans/" + draft["id"]
            self.assertEqual(self.db.query(Folder).count(), 0)
            self.assertEqual(api.post(url+"/advance", json={"step": 0}).status_code, 409)
            self.assertEqual(api.post(url+"/advance", json={"step": 2}).status_code, 409)
            self.assertEqual(api.get(url+"/pdf").status_code, 404)
            for i in range(13):
                data = {"step": i, "confirm": i == 0}
                result = api.post(url+"/advance", json=data).json()
                self.assertEqual(result["position"], i+1, result.get("failure"))
                self.assertEqual(api.post(url+"/advance", json=data).json(), result)
            self.assertEqual(result["state"], "done")
            self.assertEqual(api.get(url).json(), result)
            self.assertEqual(api.get("/plans/").json()[0]["state"], "done")
            pdf = PdfReader(io.BytesIO(api.get(url+"/pdf").content))
            self.assertIn("Day 10 exercise 10", "".join(p.extract_text() for p in pdf.pages))
        self.assertEqual(self.db.query(Task).count(), 100)
        self.assertEqual(self.db.query(Note).count(), 1)
        self.llm.assert_called_once()

    def test_failed_step_rollback_and_resume(self):
        key = self.service.propose(self.body)["id"]
        self.service.advance(key, Advance(step=0, confirm=True))
        self.service.advance(key, Advance(step=1))
        with patch("app.repositories.plan.add_tasks") as insert:
            def fail(db, target, items):
                db.add(Task(folder_id=target, text=items[0]))
                db.flush()
                raise RuntimeError("private error")
            insert.side_effect = fail
            state = self.service.advance(key, Advance(step=2))
        self.assertEqual(state["state"], "failed")
        self.assertNotIn("private", state["failure"])
        self.assertEqual(self.db.query(Task).count(), 0)
        resumed = PlanService(self.db, 1, self.llm).advance(key, Advance(step=2))
        self.assertEqual(resumed["position"], 3)
        self.assertEqual(self.db.query(Task).count(), 2)
        self.assertEqual(self.db.query(Note).count(), 1)

    def test_cancel_and_request_id(self):
        plan = self.service.propose(self.body)
        self.assertEqual(plan, self.service.propose(self.body))
        self.llm.assert_called_once()
        with self.assertRaises(ServiceError):
            self.service.propose(self.body.model_copy(update={"goal": "different"}))
        key = plan["id"]
        self.service.advance(key, Advance(step=0, confirm=True))
        self.service.cancel(key)
        self.assertEqual(self.service.advance(key, Advance(step=1))["state"], "cancelled")
        self.assertEqual(self.db.query(Folder).count(), 1)
        self.assertEqual(self.db.query(Note).count(), 0)

    def test_owner_and_folder_isolation(self):
        plan = self.service.propose(self.body)
        foreign = PlanService(self.db, 2, self.llm)
        for call in (foreign.read, foreign.cancel, foreign.download,
                     lambda key: foreign.advance(key, Advance(step=0, confirm=True))):
            with self.assertRaises(ServiceError) as exc:
                call(plan["id"])
            self.assertEqual(exc.exception.status, 404)
        self.db.add(Folder(id=9, name="Private", user_id=2))
        self.db.commit()
        with self.assertRaises(ServiceError):
            self.service.propose(self.body.model_copy(update={"folder_id": 9}))
        self.llm.assert_called_once()

    def test_unknown_tools_and_bad_dependencies(self):
        for steps in [[{"tool": "delete_folder"}], self.steps[::-1], [self.steps[2]]*2,
                      [{"tool": "tasks", "items": [" "]}], [{"tool": "pdf"}],
                      [{"tool": "folder", "name": "x", "owner": 8}]]:
            with self.assertRaises(ValidationError):
                Plan(steps=steps)
        self.llm.return_value = reply([])
        with self.assertRaises(ServiceError):
            self.service.propose(self.body)
        self.assertEqual(self.db.query(AgentPlan).count(), 0)

    def test_deleted_dependency(self):
        key = self.service.propose(self.body)["id"]
        self.service.advance(key, Advance(step=0, confirm=True))
        self.service.advance(key, Advance(step=1))
        note = self.db.query(Note).one()
        note.deleted_at = note.created_at
        self.db.commit()
        self.assertEqual(self.service.advance(key, Advance(step=2))["state"], "failed")
        self.assertEqual(self.db.query(Task).count(), 0)

    def test_incomplete_plan_never_persists(self):
        for goal in ("Create 100 tasks", "Make 10 tasks per day for 10 days"):
            with self.assertRaises(ServiceError):
                self.service.propose(self.body.model_copy(update={"goal": goal}))
        self.assertEqual(self.db.query(AgentPlan).count(), 0)

    def test_project_context_and_invalid_pdf(self):
        self.db.add(Folder(id=9, user_id=1, name="Current"))
        self.db.commit()
        self.llm.return_value = reply(self.steps[2:])
        key = self.service.propose(self.body.model_copy(update={"folder_id": 9}))["id"]
        self.service.advance(key, Advance(step=0, confirm=True))
        self.service.render = Mock(return_value=io.BytesIO(b"broken"))
        result = self.service.advance(key, Advance(step=1))
        self.assertEqual(result["state"], "failed")
        self.assertFalse(result["has_pdf"])
        self.assertEqual(self.db.query(Task).filter_by(folder_id=9).count(), 2)
