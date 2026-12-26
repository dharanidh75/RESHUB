from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional
from app.models import Note
from app.db.session import get_db
from app.routers.item_access import items_for, require_item
from app.core.auth import get_current_user, User

router = APIRouter(prefix="/folders/{folder_id}/notes", tags=["notes"])


class NoteCreate(BaseModel):
    title: Optional[str] = "Untitled Note"
    content: Optional[str] = ""


class NoteUpdate(BaseModel):
    title: Optional[str] = None
    content: Optional[str] = None


@router.get("/")
def list_notes(folder_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    service = items_for(Note, folder_id, user, db)
    return [service.snapshot(item) for item in service.list_items()]


@router.post("/", status_code=201)
def create_note(folder_id: int, body: NoteCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    service = items_for(Note, folder_id, user, db)
    return service.create_one(**body.model_dump())


@router.get("/{note_id}")
def get_note(folder_id: int, note_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    service = items_for(Note, folder_id, user, db)
    return service.snapshot(require_item(service, note_id))


@router.put("/{note_id}")
def update_note(folder_id: int, note_id: int, body: NoteUpdate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    service = items_for(Note, folder_id, user, db)
    item = require_item(service, note_id)
    return service.update_one(item, body.model_dump(exclude_unset=True))


@router.delete("/{note_id}")
def delete_note(folder_id: int, note_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    service = items_for(Note, folder_id, user, db)
    item = require_item(service, note_id)
    service.delete_one(item, user.id)
    return {"message": "Note deleted"}
