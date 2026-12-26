from app.models import Note, Task
from app.services.folder import FolderService, MissingFolder
from app.services.item import ItemService


def item_tool(tool: str, args: dict, db, folder_id: int | None, owner: int) -> dict:
    try:
        if folder_id is None:
            raise MissingFolder()
        FolderService(db, owner).get(folder_id)
    except MissingFolder:
        return {"status": "error", "message": "Open a project folder first."}
    task = tool.endswith("_todo")
    model, field, arg = (Task, "text", "todo_name") if task else (Note, "title", "note_title")
    label = args[arg].strip()
    if not label or len(label) > (500 if task else 300):
        return {"status": "invalid", "message": "Please provide a valid, shorter name."}
    service = ItemService(db, folder_id, model)
    if tool.startswith("create_"):
        service.create_one(**({"text": label} if task else {"title": label, "content": ""}))
        action = "created"
    else:
        matches = service.named_matches(label)
        if not matches:
            return {"status": "not_found", "message": "No matching item found."}
        if len(matches) != 1 or getattr(matches[0], field).casefold() != label.casefold():
            return {"status": "ambiguous", "message": "Specify one exact name or select it in the workspace."}
        service.delete_one(matches[0], owner)
        action = "deleted"
    return {"status": "success", "message": f"{model.__name__} **{label}** {action}.",
            "intent": "task_agent" if task else "notes_agent"}
