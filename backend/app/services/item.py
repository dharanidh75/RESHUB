"""Note and task writes participate in the caller's transaction."""
from hashlib import sha256
from app.core.errors import ServiceError
from app.repositories.folder import lock_folder
from datetime import datetime, timezone
from app.models import AuditLog, Note, Task
from app.repositories.calendar import remove_slot
from app.repositories.item import ItemRepository
from app.db.transactions import transaction as transaction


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
        if self.model is Task and "deadline" in fields and fields["deadline"] != item.deadline:
            remove_slot(self.db, item.id)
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

    def create_task(self, owner, body, key):
        with transaction(self.db):
            if lock_folder(self.db, owner, self.folder_id) is None:
                raise ServiceError(404, "Folder not found")
            fields = body.model_dump()
            if key is not None:
                digest = sha256(body.model_dump_json().encode()).hexdigest()
                existing = self.repo.task_request(str(key))
                if existing is not None:
                    if existing.deleted_at or existing.request_digest != digest:
                        raise ServiceError(409, "This request ID has already been used.")
                    return self.snapshot(existing)
                fields.update(request_id=str(key), request_digest=digest)
            return self.snapshot(self.create(**fields))

    def create_one(self, **fields):
        with transaction(self.db):
            return self.snapshot(self.create(**fields))

    def update_one(self, item, fields):
        with transaction(self.db):
            self.update(item, fields)
            return self.snapshot(item)

    def delete_one(self, item, owner):
        with transaction(self.db):
            self.delete(item, owner)

    def snapshot(self, row):
        result = dict(id=row.id, created_at=str(row.created_at))
        if self.model is Note:
            return dict(result, title=row.title, content=row.content, updated_at=str(row.updated_at))
        return dict(result, text=row.text, completed=row.completed,
                    deadline=str(row.deadline) if row.deadline else None)
