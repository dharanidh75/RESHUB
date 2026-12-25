from fastapi import APIRouter, Depends
from resource_schemas import DriveFileLink, DriveView
from resource_service import ResourceService
from routers.resources import resources_for

router = APIRouter(prefix="/folders", tags=["drive"])


@router.post("/{folder_id}/drive-files")
def link_drive_file(file_data: DriveFileLink, service: ResourceService = Depends(resources_for)):
    return {"message": "Drive file linked", "resource": service.link(file_data)}


@router.get("/{folder_id}/drive-files")
def get_drive_files(service: ResourceService = Depends(resources_for)) -> list[DriveView]:
    return service.links()


@router.delete("/{folder_id}/drive-files/{resource_id}")
def delete_drive_file(resource_id: int, service: ResourceService = Depends(resources_for)):
    service.unlink(resource_id)
    return {"message": "Resource unlinked"}
