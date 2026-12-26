from app.models import Note, Task
from sqlalchemy import select, func
from sqlalchemy.orm import defer


class ItemRepository:
    def __init__(self, db, folder_id, model):
        self.db = db
        self.folder_id = folder_id
        self.model = model

    def active(self):
        return select(self.model).where(
            self.model.folder_id == self.folder_id, self.model.deleted_at.is_(None)
        )

    def task_request(self, request_id):
        # Include deleted rows so a delayed retry cannot resurrect a deleted task.
        return self.db.scalar(select(Task).where(
            Task.folder_id == self.folder_id, Task.request_id == request_id))

    def list_items(self):
        order = Note.updated_at.desc() if self.model is Note else Task.created_at
        query = self.active().order_by(order, self.model.id)
        if self.model is Task:
            query = query.options(defer(Task.request_id), defer(Task.request_digest))
        return self.db.scalars(query).all()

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
