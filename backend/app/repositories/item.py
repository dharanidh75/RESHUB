from app.models import Note, Task
from sqlalchemy import select, func


class ItemRepository:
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
