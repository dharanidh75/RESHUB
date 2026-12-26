"""Index lifecycle: False = pending, True = searchable, NULL = failed."""
import logging

logger = logging.getLogger(__name__)


def enqueue_restore(db, tasks, item, kind):

    if kind == "resource":
        resources = [item]
    elif kind == "folder":
        from app.repositories.resource import restore_resources
        resources = restore_resources(db, item.id)
    else:
        return
    for resource in resources:
        resource.indexed = False
        tasks.add_task(index_resource, resource.id)


def index_resource(resource_id, *, factory=None, indexer=None, storage=None):
    from app.db.session import SessionLocal
    from app.repositories.resource import indexing_target
    from app.db.transactions import transaction

    from pathlib import Path
    from app.integrations.storage import ResourceStorage
    with (factory or SessionLocal)() as db, transaction(db):
        resource = indexing_target(db, resource_id)
        if resource is None:
            return
        try:
            path = (storage or ResourceStorage()).checked(resource.folder_id, Path(resource.filepath))
            if indexer is None:
                from app.rag.indexer import index_file as indexer
            if not indexer(str(path), resource.folder_id, resource.id):
                raise ValueError("Indexing did not complete")
            resource.indexed = True
        except Exception:
            logger.error("index_failed resource_id=%s", resource_id)
            resource.indexed = None



def recover_pending(factory, limit=16):
    """Replay committed uploads whose post-response task never ran."""
    from app.repositories.resource import pending_ids
    with factory() as db:
        ids = pending_ids(db, limit)
    for resource_id in ids:
        try:
            index_resource(resource_id, factory=factory)
        except Exception as exc:
            logger.error("index_recovery_failed error=%s", type(exc).__name__)
