from uuid import UUID
from fastapi import APIRouter, Depends, Header
from sqlalchemy.orm import Session
from app.schemas.calendar import TaskCreate, TaskUpdate
from app.models import Task
from app.services.item import ItemService
from app.db.session import get_db
from app.routers.item_access import items_for, require_item
from app.core.auth import get_current_user, User

router = APIRouter(prefix="/folders/{folder_id}/tasks", tags=["tasks"])


@router.get("/")
def list_tasks(folder_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    service = items_for(Task, folder_id, user, db)
    return [service.snapshot(item) for item in service.list_items()]


@router.post("/", status_code=201)
def create_task(folder_id: int, body: TaskCreate, db: Session = Depends(get_db),
                user: User = Depends(get_current_user), idempotency_key: UUID | None = Header(None)):
    return ItemService(db, folder_id, Task).create_task(user.id, body, idempotency_key)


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
