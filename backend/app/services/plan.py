"""Plan once. Each confirmed action and its receipt commit together."""
import json
import logging
from uuid import uuid4


from app.agents.prompts import PLAN_SYSTEM
from app.models import AgentPlan, Note
from app.services.calendar import CalendarService
from app.views.document_renderers import _make_pdf
from app.core.errors import ServiceError
from app.repositories.folder import find_folder, lock_folder
from app.schemas.folder import FolderCreate, FolderView
from app.services.folder import FolderService
from app.services.item import ItemService
from app.repositories import plan as repo
from app.schemas.plan import Plan
from app.core.settings import MODEL
from app.db.transactions import transaction
from app.repositories.user import lock_active_owner

logger = logging.getLogger(__name__)


def view(row):
    return dict(id=row.id, goal=row.goal, steps=row.steps, position=row.position,
                state=row.state, failure=row.failure, target=row.target, receipts=row.receipts,
                has_pdf=row.state == "done" and row.steps[-1]["tool"] == "pdf")


class PlanService:
    def __init__(self, db, owner, complete, render=_make_pdf):
        self.db, self.owner, self.complete, self.render = db, owner, complete, render
        self.tools = {"folder": self._folder, "tasks": self._tasks,
                      "note": self._note, "schedule": self._schedule, "pdf": self._pdf}

    def _access(self, folder_id, lock=False):
        if folder_id is None:
            return None
        folder = (lock_folder(self.db, self.owner, folder_id) if lock
                  else find_folder(self.db, folder_id, self.owner))
        if folder is None:
            raise ServiceError(404, "Project unavailable.")
        return folder

    def _get(self, plan_id, lock=False):
        row = repo.get(self.db, self.owner, plan_id, lock)
        if row is None:
            raise ServiceError(404, "Plan unavailable.")
        self._access(row.scope)
        return row

    def recent(self, folder_id):
        self._access(folder_id)
        return repo.recent(self.db, self.owner, folder_id)

    def read(self, plan_id):
        return view(self._get(plan_id))

    def download(self, plan_id):
        row = self._get(plan_id)
        self._access(row.target)
        if row.state != "done" or not row.pdf:
            raise ServiceError(404, "No PDF available.")
        return row.pdf

    def _existing(self, body):
        row = repo.request(self.db, self.owner, str(body.request_id))
        window = body.schedule.model_dump(mode="json") if body.schedule else None
        if row and (row.goal != body.goal or row.scope != body.folder_id or
                    next((s["window"] for s in row.steps if s["tool"] == "schedule"), None) != window):
            raise ServiceError(409, "Request ID already used for another plan.")
        return view(row) if row else None

    def propose(self, body):
        with transaction(self.db):
            self._access(body.folder_id)
            existing = self._existing(body)
            if existing:
                return existing
        try:
            response = self.complete(model=MODEL, temperature=0, max_tokens=6000,
                                     response_format={"type": "json_object"}, messages=[
                                         {"role": "system", "content": PLAN_SYSTEM},
                                         {"role": "user", "content": json.dumps({
                                             "goal": body.goal, "project_open": body.folder_id is not None,
                                             "calendar_days": body.schedule.days if body.schedule else None})}])
            plan = Plan.model_validate_json(response.choices[0].message.content or "")
            plan.check_counts(body.goal)
            if any(s.tool == "schedule" for s in plan.steps):
                raise ValueError("Only user-selected scheduling is allowed")
            if body.schedule:
                steps = plan.model_dump(mode="json")["steps"]
                tasks = [s["items"] for s in steps if s["tool"] == "tasks"]
                window = body.schedule
                if not tasks:
                    raise ServiceError(422, "Include tasks to schedule in this plan.")
                with transaction(self.db):
                    starts = CalendarService(self.db, self.owner).preview(window, list(map(len, tasks)))
                steps.insert(-1 if steps[-1]["tool"] == "pdf" else len(steps),
                             {"tool": "schedule", "window": window.model_dump(mode="json"), "starts_utc": starts})
                plan = Plan(steps=steps)
        except ServiceError:
            raise
        except (ValueError, TypeError, IndexError) as exc:
            raise ServiceError(422, "No valid plan. Specify a project and up to 100 distinct tasks.") from exc
        except Exception as exc:
            logger.warning("planner_unavailable error=%s", type(exc).__name__)
            raise ServiceError(503, "Planner unavailable. Retry your request.") from exc
        creating = plan.steps[0].tool == "folder"
        if not creating and body.folder_id is None:
            raise ServiceError(422, "Open a project or request a new folder.")
        with transaction(self.db):
            if lock_active_owner(self.db, self.owner) is None:
                raise ServiceError(409, "Account unavailable.")
            self._access(body.folder_id, True)
            existing = self._existing(body)
            if existing:
                return existing
            row = AgentPlan(id=str(uuid4()), owner=self.owner, request_id=str(body.request_id),
                            goal=body.goal, scope=body.folder_id, target=None if creating else body.folder_id,
                            steps=plan.model_dump(mode="json")["steps"])
            self.db.add(row)
            self.db.flush()
            return view(row)

    def cancel(self, plan_id):
        with transaction(self.db):
            row = self._get(plan_id, True)
            if row.state != "done":
                row.state, row.failure = "cancelled", None
            return view(row)

    def advance(self, plan_id, command):
        with transaction(self.db):
            if lock_active_owner(self.db, self.owner) is None:
                raise ServiceError(409, "Account unavailable.")
            row = self._get(plan_id, True)
            if command.step < row.position or row.state in {"done", "cancelled"}:
                return view(row)
            if command.step != row.position:
                raise ServiceError(409, "Complete the preceding step first.")
            if row.position == 0 and not command.confirm:
                raise ServiceError(409, "Confirm the proposed plan first.")
            step = Plan.model_validate({"steps": row.steps}).steps[row.position]
            try:
                with self.db.begin_nested():
                    target = self._access(row.target, True)
                    if not repo.verify(self.db, row.target, row.receipts):
                        raise ServiceError(409, "A previous result is missing. Restore it or cancel this plan.")
                    ids = self.tools[step.tool](row, target, step)
                    row.receipts = [*row.receipts, {"tool": step.tool, "ids": ids}]
                    row.position += 1
                    row.state = "done" if row.position == len(row.steps) else "running"
                    row.failure = None
            except ServiceError as exc:
                row.state, row.failure = "failed", exc.detail
            except Exception as exc:
                logger.error("plan_step_failed tool=%s error=%s", step.tool, type(exc).__name__)
                row.state, row.failure = "failed", "Step failed. Retry to resume at this step."
            return view(row)

    def _folder(self, row, target, step):
        service = FolderService(self.db, self.owner)
        if service.named(step.name):
            raise ServiceError(409, "Folder already exists. Rename it or cancel and replan.")
        folder = service.stage_create(FolderCreate(name=step.name))
        row.target = folder.id
        return [folder.id]

    def _tasks(self, row, target, step):
        created = repo.add_tasks(self.db, target.id, step.items)
        if sorted(r.text for r in created) != sorted(step.items):
            raise ValueError("Incomplete task group")
        return [r.id for r in created]

    def _note(self, row, target, step):
        note = ItemService(self.db, target.id, Note).create(title=step.title, content=step.content)
        return [note.id]

    def _schedule(self, row, target, step):
        return CalendarService(self.db, self.owner).schedule_plan(target.id, row.receipts, step.window, step.starts_utc)

    def _pdf(self, row, target, step):
        sections = []
        for item in row.steps[:row.position]:
            if item["tool"] == "tasks":
                sections.extend(item["items"])
            elif item["tool"] == "schedule":
                sections.extend(repo.scheduled_lines(self.db, target.id, row.receipts))
            elif item["tool"] == "note":
                sections.append(item["title"] + "\n" + item["content"])
        data = self.render(FolderView.from_row(target), [], "\n\n".join(sections)).getvalue()
        if not data.startswith(b"%PDF-") or not data.rstrip().endswith(b"%%EOF"):
            raise ValueError("Invalid PDF")
        row.pdf = data
        return []
