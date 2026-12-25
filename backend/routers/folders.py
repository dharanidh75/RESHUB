from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional
from database import get_db, Folder
from auth import get_current_user, User

router = APIRouter(prefix="/folders", tags=["folders"])


class FolderCreate(BaseModel):
    name: str
    description: Optional[str] = None


class FolderUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    is_archived: Optional[bool] = None


def folder_dict(f: Folder):
    return {
        "id": f.id,
        "name": f.name,
        "description": f.description,
        "is_archived": f.is_archived,
        "created_at": str(f.created_at),
    }


@router.get("/")
def list_folders(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    folders = db.query(Folder).filter(Folder.user_id == user.id, Folder.deleted_at.is_(None)).order_by(Folder.created_at.desc()).all()
    return [folder_dict(f) for f in folders]


@router.post("/", status_code=201)
def create_folder(body: FolderCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    folder = Folder(name=body.name, description=body.description, user_id=user.id)
    db.add(folder)
    db.commit()
    db.refresh(folder)
    return folder_dict(folder)


@router.post("/undo")
def undo_last_action(background_tasks: BackgroundTasks, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    from database import AuditLog, Folder, Note, Task, Resource
    from datetime import datetime, timedelta
    
    cutoff = datetime.utcnow() - timedelta(minutes=5)
    log = db.query(AuditLog).filter(
        AuditLog.user_id == user.id,
        AuditLog.action == "delete",
        AuditLog.created_at >= cutoff
    ).order_by(AuditLog.created_at.desc()).first()
    
    if not log:
        raise HTTPException(status_code=404, detail="No recent action to undo.")
        
    model_map = {
        "folder": Folder,
        "note": Note,
        "task": Task,
        "resource": Resource
    }
    
    model_class = model_map.get(log.target_type)
    if not model_class:
        raise HTTPException(status_code=400, detail="Unknown target type to undo.")
        
    item = db.query(model_class).filter(model_class.id == log.target_id).first()
    if item and getattr(item, "deleted_at", None) is not None:
        item.deleted_at = None
        from index_jobs import enqueue_restore
        enqueue_restore(db, background_tasks, item, log.target_type)
        db.delete(log)
        db.commit()
        
        name = ""
        if log.target_type == "folder":
            name = item.name
        elif log.target_type == "note":
            name = item.title
        elif log.target_type == "task":
            name = item.text
        elif log.target_type == "resource":
            name = item.filename
            
        return {"message": f"Restored {log.target_type}: {name}", "restored_id": item.id, "type": log.target_type, "folder_id": log.folder_id}
    else:
        raise HTTPException(status_code=400, detail="Item not found or not deleted.")


@router.get("/{folder_id}")
def get_folder(folder_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    folder = db.query(Folder).filter(Folder.id == folder_id, Folder.user_id == user.id, Folder.deleted_at.is_(None)).first()
    if not folder:
        raise HTTPException(status_code=404, detail="Folder not found")
    return folder_dict(folder)


@router.put("/{folder_id}")
def update_folder(folder_id: int, body: FolderUpdate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    folder = db.query(Folder).filter(Folder.id == folder_id, Folder.user_id == user.id, Folder.deleted_at.is_(None)).first()
    if not folder:
        raise HTTPException(status_code=404, detail="Folder not found")
    if body.name:
        folder.name = body.name
    if body.description is not None:
        folder.description = body.description
    if body.is_archived is not None:
        folder.is_archived = body.is_archived
    db.commit()
    return folder_dict(folder)


@router.delete("/{folder_id}")
def delete_folder(folder_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    folder = db.query(Folder).filter(Folder.id == folder_id, Folder.user_id == user.id, Folder.deleted_at.is_(None)).first()
    if not folder:
        raise HTTPException(status_code=404, detail="Folder not found")
    # Delete chroma collection for this folder
    try:
        from rag.chroma_store import delete_collection
        delete_collection(folder_id)
    except Exception:
        pass
    from database import AuditLog
    from datetime import datetime

    audit = AuditLog(
        user_id=user.id,
        folder_id=folder_id,
        action="delete",
        target_type="folder",
        target_id=folder.id,
        payload_snapshot={"name": folder.name}
    )
    db.add(audit)
    
    folder.deleted_at = datetime.utcnow()
    db.commit()
    return {"message": "Folder deleted"}


@router.get("/{folder_id}/stats/")
def get_folder_stats(folder_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """
    Returns resource, note, task, and chat counts for a folder.
    Used by the frontend profile page and any stats widgets.
    """
    from database import Resource, Note, Task, ChatHistory
    folder = db.query(Folder).filter(Folder.id == folder_id, Folder.user_id == user.id, Folder.deleted_at.is_(None)).first()
    if not folder:
        raise HTTPException(status_code=404, detail="Folder not found")

    resource_count  = db.query(Resource).filter(Resource.folder_id == folder_id, Resource.deleted_at.is_(None)).count()
    note_count      = db.query(Note).filter(Note.folder_id == folder_id, Note.deleted_at.is_(None)).count()
    task_count      = db.query(Task).filter(Task.folder_id == folder_id, Task.deleted_at.is_(None)).count()
    tasks_done      = db.query(Task).filter(Task.folder_id == folder_id, Task.completed.is_(True), Task.deleted_at.is_(None)).count()
    chat_count      = db.query(ChatHistory).filter(ChatHistory.folder_id == folder_id).count()

    return {
        "folder_id":        folder_id,
        "folder_name":      folder.name,
        "resources":        resource_count,
        "notes":            note_count,
        "tasks_total":      task_count,
        "tasks_completed":  tasks_done,
        "tasks_pending":    task_count - tasks_done,
        "chat_messages":    chat_count,
    }
