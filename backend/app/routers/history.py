from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from typing import Optional

from app.db.session import get_db
from app.core.auth import get_current_user, User
from app.services.history import sessions, delete_session, memory, change
from app.schemas.history import Rename
from app.routers.folder_access import get_folder_or_404

router = APIRouter(tags=["history"])


@router.get("/folders/{folder_id}/history/")
def get_folder_history(folder_id: int, summaries: bool = False, session_id: Optional[str] = None,
                       before: int | None = Query(None, gt=0), limit: int | None = Query(None, ge=1, le=100),
                       q: str | None = Query(None, max_length=200),
                       db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    get_folder_or_404(folder_id, user, db)
    return sessions(db, user.id, folder_id, summaries, session_id, before, limit, q)


@router.delete("/folders/{folder_id}/history/{session_id}")
def delete_folder_session(folder_id: int, session_id: str, db: Session = Depends(get_db),
                          user: User = Depends(get_current_user)):
    get_folder_or_404(folder_id, user, db)
    return delete_session(db, user.id, folder_id, session_id)


@router.get("/history/global/")
def get_global_history(summaries: bool = False, session_id: Optional[str] = None,
                       before: int | None = Query(None, gt=0), limit: int | None = Query(None, ge=1, le=100),
                       q: str | None = Query(None, max_length=200),
                       db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return sessions(db, user.id, None, summaries, session_id, before, limit, q)


@router.delete("/history/global/{session_id}")
def delete_global_session(session_id: str, db: Session = Depends(get_db),
                          user: User = Depends(get_current_user)):
    return delete_session(db, user.id, None, session_id)


def session_scope(session_id: str, folder_id: int | None = None,
                  db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if folder_id is not None:
        get_folder_or_404(folder_id, user, db)
    return db, (user.id, folder_id, session_id)


@router.patch("/conversations/{session_id}")
def rename(body: Rename, scope=Depends(session_scope)):
    return change(*scope, title=body.title)


@router.get("/conversations/{session_id}/memory")
def inspect_memory(scope=Depends(session_scope)):
    db, keys = scope
    return {"summary": memory(db, *keys, required=True)}


@router.delete("/conversations/{session_id}/memory")
def clear_memory(scope=Depends(session_scope)):
    return change(*scope)
