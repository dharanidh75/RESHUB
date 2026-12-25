from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional
from datetime import datetime
from database import get_db, Task
from item_service import transaction
from routers.item_access import items_for, require_item
from auth import get_current_user, User

router = APIRouter(prefix="/folders/{folder_id}/tasks", tags=["tasks"])


class TaskCreate(BaseModel):
    text: str
    deadline: Optional[datetime] = None


class TaskUpdate(BaseModel):
    text: Optional[str] = None
    completed: Optional[bool] = None
    deadline: Optional[datetime] = None


def task_dict(t: Task):
    return {
        "id": t.id,
        "text": t.text,
        "completed": t.completed,
        "deadline": str(t.deadline) if t.deadline else None,
        "created_at": str(t.created_at),
    }


@router.get("/")
def list_tasks(folder_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    service = items_for(Task, folder_id, user, db)
    return [task_dict(item) for item in service.list_items()]


@router.post("/", status_code=201)
def create_task(folder_id: int, body: TaskCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    service = items_for(Task, folder_id, user, db)
    with transaction(db):
        item = service.create(**body.model_dump())
        return task_dict(item)


@router.put("/{task_id}")
def update_task(folder_id: int, task_id: int, body: TaskUpdate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    service = items_for(Task, folder_id, user, db)
    with transaction(db):
        item = require_item(service, task_id)
        service.update(item, body.model_dump(exclude_unset=True))
        return task_dict(item)


@router.delete("/{task_id}")
def delete_task(folder_id: int, task_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    service = items_for(Task, folder_id, user, db)
    with transaction(db):
        item = require_item(service, task_id)
        service.delete(item, user.id)
    return {"message": "Task deleted"}
