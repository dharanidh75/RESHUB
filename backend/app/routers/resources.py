from pathlib import Path
from fastapi import APIRouter, BackgroundTasks, Depends, File, UploadFile, Query
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.auth import get_current_user, User
from app.db.session import get_db
from app.jobs.index_jobs import index_resource
from app.schemas.resource import ResourceView
from app.services.resource import ResourceService
from app.integrations.storage import ResourceStorage

router = APIRouter(prefix="/folders/{folder_id}/resources", tags=["resources"])


def local_storage():
    return ResourceStorage()


def resources_for(folder_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db),
                  storage: ResourceStorage = Depends(local_storage)):
    return ResourceService(db, user.id, folder_id, storage)


@router.get("/")
def list_resources(service: ResourceService = Depends(resources_for),
                   after_id: int = Query(0, ge=0),
                   limit: int | None = Query(None, ge=1, le=100)) -> list[ResourceView]:
    return service.list(after_id, limit)


@router.post("/{resource_id}/retry", status_code=202)
def retry_resource(resource_id: int, background_tasks: BackgroundTasks,
                   service: ResourceService = Depends(resources_for)) -> ResourceView:
    result = service.retry(resource_id)
    background_tasks.add_task(index_resource, result.id)
    return result


@router.post("/", status_code=201)
def upload_resource(background_tasks: BackgroundTasks, file: UploadFile = File(...),
                    service: ResourceService = Depends(resources_for)) -> ResourceView:
    result = service.upload(file.filename, file.file)
    background_tasks.add_task(index_resource, result.id)
    return result


@router.get("/{resource_id}/serve/")
def serve_resource(resource_id: int, service: ResourceService = Depends(resources_for)):
    path, name = service.download(resource_id)
    ext = Path(name).suffix.lower()
    media = {".pdf": "application/pdf", ".txt": "text/plain", ".md": "text/plain", ".csv": "text/plain"}
    disposition = "inline" if ext in (".pdf", ".txt", ".md") else "attachment"
    return FileResponse(path, filename=name, media_type=media.get(ext, "application/octet-stream"),
                        content_disposition_type=disposition, headers={"X-Content-Type-Options": "nosniff"})


@router.delete("/{resource_id}")
def delete_resource(resource_id: int, service: ResourceService = Depends(resources_for)):
    service.delete(resource_id)
    return {"message": "Resource deleted"}
