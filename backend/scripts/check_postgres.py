"""Disposable PostgreSQL integration test. Never connects to the configured application DB."""
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Barrier
from time import perf_counter

import pgserver
from sqlalchemy import select, func


def check(server, root):
    os.environ["DATABASE_URL"] = server.get_uri()
    from app.models import User, Folder, Resource, ChatHistory, Conversation
    from app.db.session import engine, SessionLocal
    from app.db.health import require_head
    from app.services.resource import ResourceService
    from app.integrations.storage import ResourceStorage
    from app.core.errors import ServiceError
    from app.services.history import save_turn

    def migrate(*args):
        subprocess.run([sys.executable, "-m", "alembic", *args], check=True,
                       cwd=Path(__file__).resolve().parents[1])

    subprocess.run([sys.executable, "-m", "scripts.prepare_db"], check=True)
    require_head(engine)
    migrate("upgrade", "head")
    migrate("downgrade", "base")
    migrate("upgrade", "head")
    with SessionLocal.begin() as db:
        db.add(User(id=1, username="test", email="test@example.org"))
        db.flush()
        db.add(Folder(id=1, name="test", user_id=1))
    storage = ResourceStorage(root)
    gate = Barrier(4)

    def upload(i):
        with SessionLocal() as db:
            gate.wait(timeout=15)
            try:
                ResourceService(db, 1, 1, storage).upload(f"{i}.txt", BytesIO(b"identical contents"))
                return 201
            except ServiceError as exc:
                return exc.status

    def turn(i):
        with SessionLocal() as db:
            gate.wait(timeout=15)
            return save_turn(db, 1, 1, "session", str(i), "answer", "general", 0)

    start = perf_counter()
    with ThreadPoolExecutor(max_workers=4) as executor:
        assert sorted(executor.map(upload, range(4))) == [201, 409, 409, 409]
        batches = list(executor.map(turn, range(8)))
    assert sum(bool(batch) for batch in batches) == 1
    assert len(list(root.rglob("*.txt"))) == 1
    with SessionLocal() as db:
        assert db.scalar(select(func.count(Resource.id))) == 1
        assert db.scalar(select(func.count(ChatHistory.id))) == 16
        assert db.scalar(select(Conversation.turns)) == 8
    print(f"PostgreSQL migration and concurrent upload/chat checks passed in {perf_counter()-start:.3f}s of workload")
    from app.models import AgentPlan, Task
    from app.services.plan import PlanService
    from app.schemas.plan import Advance
    from uuid import uuid4

    plan_id = str(uuid4())
    with SessionLocal.begin() as db:
        db.add(AgentPlan(id=plan_id, owner=1, request_id=str(uuid4()), scope=1, target=1,
                         goal="Two tasks", steps=[{"tool": "tasks", "items": ["Build", "Review"]}]))

    def confirm(_):
        with SessionLocal() as db:
            gate.wait(timeout=15)
            return PlanService(db, 1, None).advance(plan_id, Advance(step=0, confirm=True))

    with ThreadPoolExecutor(max_workers=4) as executor:
        results = list(executor.map(confirm, range(4)))
    assert all(r == results[0] and r["state"] == "done" for r in results)
    with SessionLocal() as db:
        assert db.scalar(select(func.count(Task.id))) == 2
    print("Four concurrent confirmations produced one verified task group")
    from app.schemas.calendar import Booking
    from app.services.calendar import CalendarService
    from app.models import TaskSlot
    simultaneous = Barrier(2)

    def book(task_id):
        with SessionLocal() as db:
            simultaneous.wait(timeout=15)
            try:
                CalendarService(db, 1).book(1, task_id, Booking(
                    start="2028-02-10T10:00", zone="Asia/Kolkata", minutes=30))
                return 200
            except ServiceError as exc:
                return exc.status

    with ThreadPoolExecutor(max_workers=2) as executor:
        assert sorted(executor.map(book, results[0]["receipts"][0]["ids"])) == [200, 409]
    with SessionLocal() as db:
        assert db.scalar(select(func.count(TaskSlot.task_id))) == 1
    print("Concurrent calendar bookings produced one slot and one conflict")
    from app.services.item import ItemService
    from app.schemas.calendar import TaskCreate
    key = uuid4()

    def retry(_):
        with SessionLocal() as db:
            gate.wait(timeout=15)
            return ItemService(db, 1, Task).create_task(1, TaskCreate(text="Read"), key)["id"]

    with ThreadPoolExecutor(max_workers=4) as executor:
        assert len(set(executor.map(retry, range(8)))) == 1
    with SessionLocal() as db:
        assert db.scalar(select(func.count(Task.id)).where(Task.request_id == str(key))) == 1
    print("Eight concurrent retries created exactly one task")
    engine.dispose()


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        server = pgserver.get_server(root / "pg")
        try:
            check(server, root / "uploads")
        finally:
            server.cleanup()
