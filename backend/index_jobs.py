"""Index lifecycle: False = pending, True = searchable, NULL = failed."""
import logging

logger = logging.getLogger(__name__)


def enqueue_restore(db, tasks, item, kind):
    from database import Resource

    if kind == "resource":
        resources = [item]
    elif kind == "folder":
        resources = db.query(Resource).filter_by(folder_id=item.id, deleted_at=None).all()
    else:
        return
    for resource in resources:
        resource.indexed = False
        tasks.add_task(index_resource, resource.id)


def index_resource(resource_id):
    from database import Folder, Resource, SessionLocal

    with SessionLocal() as db:
        resource = db.query(Resource).join(Folder).filter(
            Resource.id == resource_id, Resource.deleted_at.is_(None),
            Folder.deleted_at.is_(None)
        ).first()
        if resource is None:
            return
        try:
            from rag.indexer import index_file
            resource.indexed = index_file(resource.filepath, resource.folder_id, resource.id)
        except Exception:
            logger.exception("Indexing resource %s failed", resource_id)
            resource.indexed = None
        db.commit()
