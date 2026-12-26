from sqlalchemy import insert, select
from app.models import AgentPlan, Task, Note


def request(db, owner, key):
    return db.scalar(select(AgentPlan).filter_by(owner=owner, request_id=key))


def get(db, owner, plan_id, lock=False):
    stmt = select(AgentPlan).filter_by(owner=owner, id=plan_id)
    return db.scalar(stmt.with_for_update().execution_options(populate_existing=True) if lock else stmt)


def recent(db, owner, folder_id):
    return db.execute(select(AgentPlan.id, AgentPlan.goal, AgentPlan.state, AgentPlan.position)
                      .filter_by(owner=owner, scope=folder_id)
                      .order_by(AgentPlan.created_at.desc(), AgentPlan.id.desc()).limit(30)).mappings().all()


def add_tasks(db, target, items):
    stmt = insert(Task).returning(Task.id, Task.text, sort_by_parameter_order=True)
    return db.execute(stmt, [dict(folder_id=target, text=name) for name in items]).all()


def verify(db, target, receipts):
    # One lookup per type for all previously completed steps.
    for model, kind in ((Task, "tasks"), (Note, "note")):
        ids = {key for r in receipts if r["tool"] == kind for key in r["ids"]}
        if ids:
            stmt = select(model.id).where(model.folder_id == target, model.id.in_(ids),
                                          model.deleted_at.is_(None)).with_for_update(read=True)
            if set(db.scalars(stmt)) != ids:
                return False
    return True


def scheduled_lines(db, target, receipts):
    from datetime import timezone
    from zoneinfo import ZoneInfo
    from app.models import TaskSlot
    ids = next(r["ids"] for r in receipts if r["tool"] == "schedule")
    rows = db.execute(select(Task.text, TaskSlot.zone, TaskSlot.starts_at).join(
        TaskSlot, Task.id == TaskSlot.task_id).where(Task.folder_id == target, Task.id.in_(ids),
        Task.deleted_at.is_(None)).order_by(TaskSlot.starts_at)).all()
    if len(rows) != len(ids):
        raise ValueError("Schedule changed before export")
    return [f"{start.replace(tzinfo=timezone.utc).astimezone(ZoneInfo(zone)):%Y-%m-%d %H:%M} {zone} - {text}"
            for text, zone, start in rows]
