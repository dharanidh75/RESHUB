"""All requested creations share one SQL transaction."""
from app.schemas.action import CreateBatch
from app.models import Note, Task
from app.repositories.folder import lock_folder
from app.schemas.folder import FolderCreate
from app.services.folder import FolderService
from app.services.item import ItemService
from app.db.transactions import transaction
from app.repositories.user import lock_active_owner


def create_batch(db, owner, folder_id, payload):
    batch = CreateBatch.model_validate(payload)
    actions = batch.actions
    new_folder = actions[0].kind == "create_folder"
    with transaction(db):
        if lock_active_owner(db, owner) is None:
            return {"status": "error", "message": "Account unavailable."}
        if new_folder:
            folders = FolderService(db, owner)
            name = actions[0].name
            if folders.named(name):
                return {"status": "exists", "message": "Folder already exists. Nothing was created."}
            folder_id = folders.stage_create(FolderCreate(name=name)).id
        elif folder_id is None or not lock_folder(db, owner, folder_id):
            return {"status": "error", "message": "Open the target project first."}
        for action in actions[1:] if new_folder else actions:
            if action.kind == "create_note":
                ItemService(db, folder_id, Note).create(title=action.name, content="")
            else:
                ItemService(db, folder_id, Task).create(text=action.name)
        tasks = sum(a.kind == "create_todo" for a in actions)
        notes = sum(a.kind == "create_note" for a in actions)
        target = f"new folder **{actions[0].name}**" if new_folder else "this project"
        return {"status": "success", "intent": "workspace_batch", "folder_id": folder_id,
                "message": f"Created {tasks} tasks and {notes} notes in {target}."}
