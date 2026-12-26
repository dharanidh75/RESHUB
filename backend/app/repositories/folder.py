"""Owner-scoped reads shared by the workspace controllers."""
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import AuditLog, ChatHistory, Folder, Note, Resource, Task


def active_folder(folder_id: int, user_id: int):
    return (Folder.id == folder_id, Folder.user_id == user_id, Folder.deleted_at.is_(None))


def find_folder(db: Session, folder_id: int, user_id: int):
    return db.scalar(select(Folder).where(*active_folder(folder_id, user_id)))


def folder_stats(db: Session, folder_id: int, user_id: int):
    # Separate counts avoid multiplying rows across one-to-many relationships.
    def count(model, *filters):
        return select(func.count(model.id)).where(
            model.folder_id == Folder.id, *filters
        ).scalar_subquery()

    stmt = select(
        Folder.id.label("folder_id"),
        Folder.name.label("folder_name"),
        count(Resource, Resource.deleted_at.is_(None)).label("resources"),
        count(Note, Note.deleted_at.is_(None)).label("notes"),
        count(Task, Task.deleted_at.is_(None)).label("tasks_total"),
        count(Task, Task.deleted_at.is_(None), Task.completed.is_(True)).label("tasks_completed"),
        count(ChatHistory, ChatHistory.user_id == user_id).label("chat_messages"),
    ).where(*active_folder(folder_id, user_id))
    row = db.execute(stmt).mappings().one_or_none()
    if row is None:
        return None
    return dict(row, tasks_pending=row["tasks_total"] - row["tasks_completed"])


def owned_folders(db: Session, owner: int, name: str | None = None):
    stmt = select(Folder).where(Folder.user_id == owner, Folder.deleted_at.is_(None))
    if name is not None:
        stmt = stmt.where(func.lower(Folder.name) == name.lower()).limit(2)
    return db.scalars(stmt.order_by(Folder.created_at.desc(), Folder.id.desc())).all()


def lock_folder(db: Session, owner: int, folder_id: int):
    return db.scalar(select(Folder).where(*active_folder(folder_id, owner)).with_for_update())


def last_deletion(db: Session, owner: int, cutoff):
    return db.scalar(select(AuditLog).where(
        AuditLog.user_id == owner, AuditLog.action == "delete", AuditLog.created_at >= cutoff
    ).order_by(AuditLog.created_at.desc(), AuditLog.id.desc()).limit(1).with_for_update())


def restore_target(db: Session, owner: int, log: AuditLog):
    model = {"folder": Folder, "note": Note, "task": Task, "resource": Resource}.get(log.target_type)
    if model is None:
        return None
    stmt = select(model).where(model.id == log.target_id, model.deleted_at.is_not(None))
    if model is Folder:
        stmt = stmt.where(Folder.id == log.folder_id, Folder.user_id == owner)
    else:
        stmt = stmt.join(Folder).where(*active_folder(log.folder_id, owner))
    return db.scalar(stmt.with_for_update())


def resource_headers(db: Session, folder_id: int, owner: int):
    return db.execute(select(Resource.filename, Resource.indexed).join(Folder).where(
        *active_folder(folder_id, owner), Resource.deleted_at.is_(None)
    )).all()
