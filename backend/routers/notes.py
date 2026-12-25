from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional
from database import get_db, Note
from item_service import transaction
from routers.item_access import items_for, require_item
from auth import get_current_user, User

router = APIRouter(prefix="/folders/{folder_id}/notes", tags=["notes"])


class NoteCreate(BaseModel):
    title: Optional[str] = "Untitled Note"
    content: Optional[str] = ""


class NoteUpdate(BaseModel):
    title: Optional[str] = None
    content: Optional[str] = None


def note_dict(n: Note):
    return {
        "id": n.id,
        "title": n.title,
        "content": n.content,
        "created_at": str(n.created_at),
        "updated_at": str(n.updated_at),
    }


@router.get("/")
def list_notes(folder_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    service = items_for(Note, folder_id, user, db)
    return [note_dict(item) for item in service.list_items()]


@router.post("/", status_code=201)
def create_note(folder_id: int, body: NoteCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    service = items_for(Note, folder_id, user, db)
    with transaction(db):
        item = service.create(**body.model_dump())
        return note_dict(item)


@router.get("/{note_id}")
def get_note(folder_id: int, note_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    service = items_for(Note, folder_id, user, db)
    return note_dict(require_item(service, note_id))


@router.put("/{note_id}")
def update_note(folder_id: int, note_id: int, body: NoteUpdate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    service = items_for(Note, folder_id, user, db)
    with transaction(db):
        item = require_item(service, note_id)
        service.update(item, body.model_dump(exclude_unset=True))
        return note_dict(item)


@router.delete("/{note_id}")
def delete_note(folder_id: int, note_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    service = items_for(Note, folder_id, user, db)
    with transaction(db):
        item = require_item(service, note_id)
        service.delete(item, user.id)
    return {"message": "Note deleted"}
