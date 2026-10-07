from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel
from database import get_db, Folder, ExternalResource
from auth import get_current_user, User

router = APIRouter(prefix="/folders", tags=["drive"])

class DriveFileLink(BaseModel):
    external_id: str
    name: str
    mime_type: str
    url: str

@router.post("/{folder_id}/drive-files")
def link_drive_file(
    folder_id: int,
    file_data: DriveFileLink,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    folder = db.query(Folder).filter(Folder.id == folder_id, Folder.user_id == user.id, Folder.deleted_at.is_(None)).first()
    if not folder:
        raise HTTPException(status_code=404, detail="Folder not found")

    new_resource = ExternalResource(
        provider="google_drive",
        external_id=file_data.external_id,
        name=file_data.name,
        mime_type=file_data.mime_type,
        url=file_data.url,
        folder_id=folder.id
    )
    db.add(new_resource)
    db.commit()
    db.refresh(new_resource)
    
    return {"message": "Drive file linked", "resource": new_resource}

@router.get("/{folder_id}/drive-files")
def get_drive_files(
    folder_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    folder = db.query(Folder).filter(Folder.id == folder_id, Folder.user_id == user.id, Folder.deleted_at.is_(None)).first()
    if not folder:
        raise HTTPException(status_code=404, detail="Folder not found")

    resources = db.query(ExternalResource).filter(ExternalResource.folder_id == folder.id).all()
    return resources

@router.delete("/{folder_id}/drive-files/{resource_id}")
def delete_drive_file(
    folder_id: int,
    resource_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    folder = db.query(Folder).filter(Folder.id == folder_id, Folder.user_id == user.id, Folder.deleted_at.is_(None)).first()
    if not folder:
        raise HTTPException(status_code=404, detail="Folder not found")

    resource = db.query(ExternalResource).filter(ExternalResource.id == resource_id, ExternalResource.folder_id == folder.id).first()
    if not resource:
        raise HTTPException(status_code=404, detail="Resource not found")
        
    db.delete(resource)
    db.commit()
    return {"message": "Resource unlinked"}
