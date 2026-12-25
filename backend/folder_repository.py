"""Owner-scoped reads shared by the workspace controllers."""
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from database import ChatHistory, Folder, Note, Resource, Task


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
