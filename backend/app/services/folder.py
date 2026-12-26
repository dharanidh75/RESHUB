from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.repositories import folder as repo
from app.repositories.resource import duplicate
from app.models import AuditLog, Folder
from app.schemas.folder import FolderCreate, FolderUpdate, FolderView
from app.jobs.index_jobs import enqueue_restore
from app.db.transactions import transaction


class MissingFolder(LookupError):
    pass


class InvalidRestore(ValueError):
    pass


def utc_now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class FolderService:
    def __init__(self, db: Session, owner: int):
        self.db = db
        self.owner = owner

    def list(self):
        return [FolderView.from_row(row) for row in repo.owned_folders(self.db, self.owner)]

    def named(self, name: str):
        return repo.owned_folders(self.db, self.owner, name)

    def get(self, folder_id: int):
        return FolderView.from_row(self._require(repo.find_folder(self.db, folder_id, self.owner)))

    def stats(self, folder_id: int):
        return self._require(repo.folder_stats(self.db, folder_id, self.owner))

    @staticmethod
    def _require(value):
        if value is None:
            raise MissingFolder("Folder not found")
        return value

    def create(self, data: FolderCreate) -> FolderView:
        with transaction(self.db):
            return self.stage_create(data)

    def stage_create(self, data: FolderCreate) -> FolderView:
        row = Folder(user_id=self.owner, **data.model_dump())
        self.db.add(row)
        self.db.flush()
        return FolderView.from_row(row)

    def update(self, folder_id: int, data: FolderUpdate) -> FolderView:
        with transaction(self.db):
            row = self._require(repo.lock_folder(self.db, self.owner, folder_id))
            for key, value in data.model_dump(exclude_none=True).items():
                setattr(row, key, value)
            return FolderView.from_row(row)

    def delete(self, folder_id: int):
        # Retain the index during reversible deletion. A rolled-back delete must
        # never remove vectors for an active folder.
        with transaction(self.db):
            row = self._require(repo.lock_folder(self.db, self.owner, folder_id))
            self.db.add(AuditLog(user_id=self.owner, folder_id=row.id, action="delete",
                                 target_type="folder", target_id=row.id,
                                 payload_snapshot={"name": row.name}))
            row.deleted_at = utc_now()

    def undo(self, tasks):
        with transaction(self.db):
            log = repo.last_deletion(self.db, self.owner, utc_now() - timedelta(minutes=5))
            if log is None:
                raise MissingFolder("No recent action to undo.")
            item = repo.restore_target(self.db, self.owner, log)
            if item is None:
                raise InvalidRestore("Item not found or not deleted.")
            kind = log.target_type
            field = {"folder": "name", "note": "title", "task": "text", "resource": "filename"}[kind]
            if kind == "resource" and item.content_sha256 and duplicate(
                    self.db, item.folder_id, item.content_sha256):
                raise InvalidRestore("An identical file already exists in this folder.")
            item.deleted_at = None
            enqueue_restore(self.db, tasks, item, kind)
            self.db.delete(log)
            return {"message": f"Restored {kind}: {getattr(item, field)}",
                    "restored_id": item.id, "type": kind, "folder_id": log.folder_id}
