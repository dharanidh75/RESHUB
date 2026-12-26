"""Resolve names explicitly and keep destructive confirmation in the UI."""
from pydantic import ValidationError

from app.schemas.folder import FolderCreate, FolderUpdate
from app.services.folder import FolderService, MissingFolder

FOLDER_TOOLS = {"create_folder", "navigate_folder", "archive_folder", "delete_folder"}


def folder_tool(tool: str, name: str, service: FolderService) -> dict:
    try:
        data = FolderCreate(name=name)
    except ValidationError:
        return {"status": "invalid", "message": "Use a folder name of 1–200 characters."}
    matches = service.named(data.name)
    if tool == "create_folder":
        if matches:
            return {"status": "exists", "message": "That folder already exists."}
        folder = service.create(data)
        return {"status": "success", "intent": "folder_agent", "folder_id": folder.id,
                "message": f"Created **{folder.name}**."}
    if not matches:
        return {"status": "not_found", "message": "No folder with that exact name."}
    if len(matches) > 1:
        return {"status": "ambiguous", "message": "Select the intended folder in the workspace."}
    folder = matches[0]
    if tool == "navigate_folder":
        return {"status": "success", "message": f"Opening **{folder.name}**.",
                "intent": "navigate_folder", "folder_id": folder.id, "folder_name": folder.name}
    if tool == "archive_folder":
        try:
            updated = service.update(folder.id, FolderUpdate(is_archived=True))
        except MissingFolder:
            return {"status": "not_found", "message": "Folder no longer available."}
        return {"status": "success", "intent": "folder_agent", "message": f"Archived **{updated.name}**."}
    return {"status": "confirmation_required",
            "message": f"To delete **{folder.name}**, select Delete on its folder card and confirm."}
