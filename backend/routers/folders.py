from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy.orm import Session

from auth import get_current_user, User
from database import get_db
from folder_schemas import FolderCreate, FolderUpdate, FolderView
from folder_service import FolderService, InvalidRestore, MissingFolder

router = APIRouter(prefix="/folders", tags=["folders"])


def folder_service(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    try:
        yield FolderService(db, user.id)
    except MissingFolder as exc:
        raise HTTPException(404, str(exc)) from exc
    except InvalidRestore as exc:
        raise HTTPException(400, str(exc)) from exc


@router.get("/")
def list_folders(service: FolderService = Depends(folder_service)) -> list[FolderView]:
    return service.list()


@router.post("/", status_code=201)
def create_folder(body: FolderCreate, service: FolderService = Depends(folder_service)) -> FolderView:
    return service.create(body)


@router.post("/undo")
def undo_last_action(background_tasks: BackgroundTasks, service: FolderService = Depends(folder_service)):
    return service.undo(background_tasks)


@router.get("/{folder_id}")
def get_folder(folder_id: int, service: FolderService = Depends(folder_service)) -> FolderView:
    return service.get(folder_id)


@router.put("/{folder_id}")
def update_folder(folder_id: int, body: FolderUpdate,
                  service: FolderService = Depends(folder_service)) -> FolderView:
    return service.update(folder_id, body)


@router.delete("/{folder_id}")
def delete_folder(folder_id: int, service: FolderService = Depends(folder_service)):
    service.delete(folder_id)
    return {"message": "Folder deleted"}


@router.get("/{folder_id}/stats/")
def get_folder_stats(folder_id: int, service: FolderService = Depends(folder_service)):
    return service.stats(folder_id)
