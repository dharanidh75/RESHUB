"""Index lifecycle: False = pending, True = searchable, NULL = failed."""
import logging

logger = logging.getLogger(__name__)


def enqueue_restore(db, tasks, item, kind):

    if kind == "resource":
        resources = [item]
    elif kind == "folder":
        from resource_repository import restore_resources
        resources = restore_resources(db, item.id)
    else:
        return
    for resource in resources:
        resource.indexed = False
        tasks.add_task(index_resource, resource.id)


def index_resource(resource_id):
    from database import SessionLocal
    from resource_repository import indexing_target
    from transactions import transaction

    with SessionLocal() as db, transaction(db):
        resource = indexing_target(db, resource_id)
        if resource is None:
            return
        try:
            from rag.indexer import index_file
            resource.indexed = index_file(resource.filepath, resource.folder_id, resource.id)
        except Exception:
            logger.error("index_failed resource_id=%s", resource_id)
            resource.indexed = None

