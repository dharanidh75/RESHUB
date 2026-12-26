"""Apply the same SQL visibility rules to all vector read paths."""
from app.repositories.resource import searchable_ids


def active_filter(ids):
    if not ids:
        raise ValueError("Empty resource scope")
    return {"resource_id": {"$in": list(ids)}}


def excerpts(db, owner, folder_id, collection_for, limit):
    ids = searchable_ids(db, folder_id, owner)
    if not ids:
        return []
    return collection_for(folder_id).get(where=active_filter(ids), limit=limit,
                                         include=["documents"]).get("documents") or []
