from sqlalchemy import select
from sqlalchemy.orm import Session
from database import Resource, ExternalResource, Folder
from folder_repository import active_folder


def resources(db: Session, folder_id: int):
    return db.scalars(select(Resource).where(
        Resource.folder_id == folder_id, Resource.deleted_at.is_(None))).all()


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
        Resource.id == resource_id, Resource.deleted_at.is_(None), Folder.deleted_at.is_(None)).with_for_update(of=Resource))


def restore_resources(db: Session, folder_id: int):
    return db.query(Resource).filter_by(folder_id=folder_id, deleted_at=None).all()
