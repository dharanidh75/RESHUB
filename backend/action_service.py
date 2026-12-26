"""All requested creations share one SQL transaction."""
from action_schemas import CreateBatch
from database import Note, Task
from folder_repository import lock_folder
from folder_schemas import FolderCreate
from folder_service import FolderService
from item_service import ItemService
from transactions import transaction
from user_repository import lock_active_owner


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
