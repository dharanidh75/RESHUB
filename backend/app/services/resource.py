from pathlib import Path
from typing import BinaryIO
from sqlalchemy.orm import Session

from app.models import AuditLog, Resource, ExternalResource
from app.core.errors import ServiceError
from app.repositories.folder import find_folder, lock_folder
from app.services.folder import utc_now
from app.schemas.resource import ResourceView, DriveView, DriveFileLink
from app.integrations.storage import ResourceStorage
from app.db.transactions import transaction
from app.repositories import resource as repo


def view(row: Resource):
    return ResourceView(id=row.id, filename=row.filename, indexed=row.indexed, uploaded_at=str(row.uploaded_at))


class ResourceService:
    def __init__(self, db: Session, owner: int, folder_id: int, storage: ResourceStorage):
        self.db, self.owner, self.folder_id, self.storage = db, owner, folder_id, storage

    def authorize(self, *, lock=False):
        folder = (lock_folder(self.db, self.owner, self.folder_id) if lock
                  else find_folder(self.db, self.folder_id, self.owner))
        if not folder:
            raise ServiceError(404, "Folder not found")

    def list(self, after_id=0, limit=None):
        self.authorize()
        return [view(row) for row in repo.resources(self.db, self.folder_id, after_id, limit)]

    def upload(self, filename: str, stream: BinaryIO):
        self.authorize()
        name, data, digest = self.storage.prepare(filename, stream)
        path = None
        try:
            with transaction(self.db):
                self.authorize(lock=True)
                if repo.duplicate(self.db, self.folder_id, digest):
                    raise ServiceError(409, "This file already exists in this folder.")
                path = self.storage.store(self.folder_id, name, data)
                row = Resource(filename=name, filepath=str(path), folder_id=self.folder_id,
                               content_sha256=digest)
                self.db.add(row)
                self.db.flush()
                return view(row)
        except Exception:
            if path is not None:
                self.storage.discard(path)
            raise

    def retry(self, resource_id: int):
        with transaction(self.db):
            self.authorize(lock=True)
            row = repo.resource(self.db, self.folder_id, resource_id, lock=True)
            if row is None:
                raise ServiceError(404, "Resource not found")
            if row.indexed is not None:
                raise ServiceError(409, "Only failed indexing jobs can be retried.")
            row.indexed = False
            return view(row)

    def download(self, resource_id: int):
        self.authorize()
        row = repo.resource(self.db, self.folder_id, resource_id)
        if not row:
            raise ServiceError(404, "Resource not found")
        path = self.storage.checked(self.folder_id, Path(row.filepath))
        if not path.is_file():
            raise ServiceError(404, "File not found on disk")
        return path, row.filename

    def delete(self, resource_id: int):
        # Retain bytes and vectors for undo. Reads filter on active SQL records.
        with transaction(self.db):
            self.authorize(lock=True)
            row = repo.resource(self.db, self.folder_id, resource_id, lock=True)
            if not row:
                raise ServiceError(404, "Resource not found")
            self.db.add(AuditLog(user_id=self.owner, folder_id=self.folder_id,
                                 action="delete", target_type="resource", target_id=row.id,
                                 payload_snapshot={"filename": row.filename}))
            row.deleted_at = utc_now()

    def links(self):
        self.authorize()
        return [DriveView.model_validate(row) for row in repo.drive_links(self.db, self.folder_id)]

    def link(self, data: DriveFileLink):
        with transaction(self.db):
            self.authorize(lock=True)
            row = ExternalResource(provider="google_drive", folder_id=self.folder_id, **data.model_dump())
            self.db.add(row)
            self.db.flush()
            return DriveView.model_validate(row)

    def unlink(self, resource_id: int):
        with transaction(self.db):
            self.authorize(lock=True)
            row = repo.drive_link(self.db, self.folder_id, resource_id)
            if row is None:
                raise ServiceError(404, "Resource not found")
            self.db.delete(row)


def project_headers(db: Session, owner: int, folder_id: int):
    from app.repositories.folder import resource_headers
    return resource_headers(db, folder_id, owner)


def project_evidence(db: Session, owner: int, folder_id: int, question: str, retrieve):
    ids = repo.searchable_ids(db, folder_id, owner)
    return retrieve(folder_id, question, ids) if ids else []
