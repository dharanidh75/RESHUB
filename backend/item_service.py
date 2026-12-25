"""Shared note and task operations for HTTP and workspace tools."""
from contextlib import contextmanager
from datetime import datetime, timezone

from sqlalchemy import select, func
from database import AuditLog, Note, Task


@contextmanager
def transaction(db):
    """Finish the session transaction, including any earlier authorization read."""
    try:
        yield
        db.commit()
    except Exception:
        db.rollback()
        raise


class ItemService:
    def __init__(self, db, folder_id, model):
        self.db = db
        self.folder_id = folder_id
        self.model = model

    def active(self):
        return select(self.model).where(
            self.model.folder_id == self.folder_id, self.model.deleted_at.is_(None)
        )

    def list_items(self):
        order = Note.updated_at.desc() if self.model is Note else Task.created_at
        return self.db.scalars(self.active().order_by(order, self.model.id)).all()

    def get(self, item_id):
        return self.db.scalar(self.active().where(self.model.id == item_id))

    def named_matches(self, name):
        """Two results suffice to detect ambiguity. Prefer exact matches."""
        if not name.strip():
            return []
        column = Note.title if self.model is Note else Task.text
        value = name.strip().lower()
        for condition in (func.lower(column) == value,
                          func.lower(column).contains(value, autoescape=True)):
            rows = self.db.scalars(self.active().where(condition).limit(2)).all()
            if rows:
                return rows
        return []

    def create(self, **fields):
        item = self.model(folder_id=self.folder_id, **fields)
        self.db.add(item)
        self.db.flush()
        return item

    def update(self, item, fields):
        allowed = ("title", "content") if self.model is Note else ("text", "completed", "deadline")
        for key in allowed:
            if key in fields and (fields[key] is not None or key == "deadline"):
                setattr(item, key, fields[key])
        self.db.flush()

    def delete(self, item, user_id):
        snapshot = ({"title": item.title} if self.model is Note else
                    {"text": item.text, "completed": item.completed})
        self.db.add(AuditLog(user_id=user_id, folder_id=self.folder_id, action="delete",
                             target_type=self.model.__name__.lower(), target_id=item.id,
                             payload_snapshot=snapshot))
        item.deleted_at = datetime.now(timezone.utc).replace(tzinfo=None)
