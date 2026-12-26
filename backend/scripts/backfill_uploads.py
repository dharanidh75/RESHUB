"""Offline maintenance for pre-M2 uploads. Never delete or merge user data."""
from collections import Counter
from pathlib import Path

from app.core.errors import ServiceError
from app.repositories.folder import lock_folder
from app.repositories import resource as repo
from app.integrations.storage import ResourceStorage, file_digest
from app.db.transactions import transaction


def backfill(factory, storage):
    counts = Counter()
    cursor = 0
    while True:
        with factory() as db:
            rows = repo.legacy_uploads(db, cursor, 100)
        if not rows:
            return dict(counts)
        for cursor, folder_id, owner in rows:
            try:
                with factory() as db, transaction(db):
                    if not lock_folder(db, owner, folder_id):
                        continue
                    row = repo.resource(db, folder_id, cursor, lock=True)
                    if row is None or row.content_sha256:
                        continue
                    digest = file_digest(storage.checked(folder_id, Path(row.filepath)))
                    if repo.duplicate(db, folder_id, digest):
                        counts["duplicates_preserved"] += 1
                        continue
                    row.content_sha256 = digest
                counts["updated"] += 1
            except (OSError, ServiceError):
                counts["unavailable"] += 1


if __name__ == "__main__":
    from app.db.session import SessionLocal
    print(backfill(SessionLocal, ResourceStorage()))
