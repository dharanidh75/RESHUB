from fastapi import HTTPException

from app.services.item import ItemService
from app.routers.folder_access import get_folder_or_404


def items_for(model, folder_id, user, db):
    get_folder_or_404(folder_id, user, db)
    return ItemService(db, folder_id, model)


def require_item(service, item_id):
    item = service.get(item_id)
    if item is None:
        raise HTTPException(404, f"{service.model.__name__} not found")
    return item
