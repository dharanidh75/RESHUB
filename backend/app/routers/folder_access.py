from fastapi import HTTPException

from app.repositories.folder import find_folder


def get_folder_or_404(folder_id, user, db):
    folder = find_folder(db, folder_id, user.id)
    if folder is None:
        raise HTTPException(404, "Folder not found")
    return folder
