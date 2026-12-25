from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional
from datetime import datetime
from database import get_db, Task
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


@router.get("/")
def list_tasks(folder_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    service = items_for(Task, folder_id, user, db)
    return [service.snapshot(item) for item in service.list_items()]


@router.post("/", status_code=201)
def create_task(folder_id: int, body: TaskCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    service = items_for(Task, folder_id, user, db)
    return service.create_one(**body.model_dump())


@router.put("/{task_id}")
def update_task(folder_id: int, task_id: int, body: TaskUpdate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    service = items_for(Task, folder_id, user, db)
    item = require_item(service, task_id)
    return service.update_one(item, body.model_dump(exclude_unset=True))


@router.delete("/{task_id}")
def delete_task(folder_id: int, task_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    service = items_for(Task, folder_id, user, db)
    item = require_item(service, task_id)
    service.delete_one(item, user.id)
    return {"message": "Task deleted"}
