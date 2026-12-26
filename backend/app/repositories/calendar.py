from datetime import timedelta
from sqlalchemy import select, or_, and_
from app.models import Folder, Task, TaskSlot


def active(owner):
    return (Folder.user_id == owner, Folder.deleted_at.is_(None), Task.deleted_at.is_(None))


def schedule_rows(db, owner, start, end, folder_id=None, reminders=False):
    stmt = select(Task.id, Task.text, Task.completed, Task.deadline, Task.folder_id, Folder.name,
                  TaskSlot.starts_at, TaskSlot.zone, TaskSlot.kind, TaskSlot.remind_at, TaskSlot.series
                  ).select_from(Task).join(Folder, Folder.id == Task.folder_id).outerjoin(
                      TaskSlot, TaskSlot.task_id == Task.id).where(*active(owner))
    if folder_id is not None:
        stmt = stmt.where(Folder.id == folder_id)
    if reminders:
        stmt = stmt.where(Task.completed.is_(False), TaskSlot.remind_at <= start, Task.deadline > start)
    else:
        stmt = stmt.where(or_(and_(TaskSlot.starts_at.is_(None), Task.deadline >= start, Task.deadline < end),
                              and_(TaskSlot.starts_at < end, Task.deadline > start)))
    return db.execute(stmt.order_by(Task.deadline, Task.id)).all()


def busy(db, owner, start, end, exclude=None):
    stmt = select(TaskSlot.starts_at, Task.deadline).select_from(Task).join(Folder).join(
        TaskSlot, TaskSlot.task_id == Task.id).where(*active(owner), Task.completed.is_(False),
                                                    TaskSlot.starts_at < end, Task.deadline > start)
    if exclude is not None:
        stmt = stmt.where(Task.id != exclude)
    return db.execute(stmt.order_by(TaskSlot.starts_at)).all()


def locked_tasks(db, owner, folder_id, ids):
    return db.scalars(select(Task).join(Folder).where(*active(owner), Task.folder_id == folder_id,
                      Task.id.in_(ids)).order_by(Task.id).with_for_update(of=Task)
                      .execution_options(populate_existing=True)).all()


def slot(db, task_id):
    return db.get(TaskSlot, task_id)


def remove_slot(db, task_id):
    row = slot(db, task_id)
    if row:
        db.delete(row)


def write(db, task, start, timing, kind, series=None, existing=None):
    task.deadline = start + timedelta(minutes=timing.minutes)
    row = existing or TaskSlot(task_id=task.id)
    row.starts_at, row.zone, row.kind = start, timing.zone, kind
    row.series = series
    row.remind_at = start - timedelta(minutes=timing.reminder) if timing.reminder is not None else None
    db.add(row)


def copies(db, task, count):
    rows = [Task(folder_id=task.folder_id, text=task.text) for _ in range(count)]
    db.add_all(rows)
    db.flush()
    return rows
