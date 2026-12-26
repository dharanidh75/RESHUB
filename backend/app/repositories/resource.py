from sqlalchemy import select
from sqlalchemy.orm import Session
from app.models import Resource, ExternalResource, Folder
from app.repositories.folder import active_folder


def resources(db: Session, folder_id: int, after_id=0, limit=None):
    stmt = select(Resource.id, Resource.filename, Resource.indexed, Resource.uploaded_at).where(
        Resource.folder_id == folder_id, Resource.deleted_at.is_(None), Resource.id > after_id)
    return db.execute(stmt.order_by(Resource.id).limit(limit)).all()


def duplicate(db: Session, folder_id: int, digest: str):
    return db.scalar(select(Resource.id).where(Resource.folder_id == folder_id,
                     Resource.deleted_at.is_(None), Resource.content_sha256 == digest)) is not None


def pending_ids(db: Session, limit: int):
    return db.scalars(select(Resource.id).join(Folder).where(
        Resource.indexed.is_(False), Resource.deleted_at.is_(None), Folder.deleted_at.is_(None)
    ).order_by(Resource.id).limit(limit).with_for_update(of=Resource, skip_locked=True)).all()


def resource(db: Session, folder_id: int, resource_id: int, lock=False):
    stmt = select(Resource).where(Resource.folder_id == folder_id, Resource.id == resource_id,
                                  Resource.deleted_at.is_(None))
    return db.scalar(stmt.with_for_update() if lock else stmt)


def searchable_ids(db: Session, folder_id: int, owner: int):
    return db.scalars(select(Resource.id).join(Folder).where(
        *active_folder(folder_id, owner), Resource.deleted_at.is_(None), Resource.indexed.is_(True))).all()


def drive_links(db: Session, folder_id: int):
    return db.scalars(select(ExternalResource).filter_by(folder_id=folder_id)).all()


def drive_link(db: Session, folder_id: int, resource_id: int):
    return db.scalar(select(ExternalResource).filter_by(folder_id=folder_id, id=resource_id).with_for_update())


def indexing_target(db: Session, resource_id: int):
    return db.scalar(select(Resource).join(Folder).where(
        Resource.id == resource_id, Resource.indexed.is_(False), Resource.deleted_at.is_(None),
        Folder.deleted_at.is_(None)).with_for_update(of=Resource, skip_locked=True))


def restore_resources(db: Session, folder_id: int):
    return db.query(Resource).filter_by(folder_id=folder_id, deleted_at=None).all()


def legacy_uploads(db, after_id, limit):
    return db.execute(select(Resource.id, Resource.folder_id, Folder.user_id).join(Folder).where(
        Resource.content_sha256.is_(None), Resource.deleted_at.is_(None),
        Folder.deleted_at.is_(None), Resource.id > after_id
    ).order_by(Resource.id).limit(limit)).all()
