"""Note and task writes participate in the caller's transaction."""
from datetime import datetime, timezone
from database import AuditLog, Note
from item_repository import ItemRepository
from transactions import transaction as transaction


class ItemService:
    def __init__(self, db, folder_id, model):
        self.db = db
        self.folder_id = folder_id
        self.model = model
        self.repo = ItemRepository(db, folder_id, model)

    def list_items(self):
        return self.repo.list_items()

    def get(self, item_id):
        return self.repo.get(item_id)

    def named_matches(self, name):
        return self.repo.named_matches(name)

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
