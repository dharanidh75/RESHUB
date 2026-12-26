from datetime import datetime, timezone
from fastapi import APIRouter, Depends
from auth import get_current_user
from database import get_db
from calendar_service import CalendarService
from calendar_schemas import Booking

router = APIRouter(tags=["calendar"])


def calendar(db=Depends(get_db), user=Depends(get_current_user)):
    return CalendarService(db, user.id)


@router.get("/calendar/")
def events(start: datetime, end: datetime, folder_id: int | None = None, service=Depends(calendar)):
    return service.events(start, end, folder_id)


@router.get("/calendar/reminders")
def reminders(service=Depends(calendar)):
    now = datetime.now(timezone.utc)
    return service.events(now, now, reminders=True)


@router.put("/folders/{folder_id}/tasks/{task_id}/schedule")
def schedule(folder_id: int, task_id: int, body: Booking, service=Depends(calendar)):
    return service.book(folder_id, task_id, body)


@router.delete("/folders/{folder_id}/tasks/{task_id}/schedule")
def clear(folder_id: int, task_id: int, service=Depends(calendar)):
    return service.clear(folder_id, task_id)
