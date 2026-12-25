from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from typing import Optional

from database import get_db
from auth import get_current_user, User
from history_service import sessions, delete_session
from routers.folder_access import get_folder_or_404

router = APIRouter(tags=["history"])


@router.get("/folders/{folder_id}/history/")
def get_folder_history(folder_id: int, summaries: bool = False, session_id: Optional[str] = None,
                       db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    get_folder_or_404(folder_id, user, db)
    return sessions(db, user.id, folder_id, summaries, session_id)


@router.delete("/folders/{folder_id}/history/{session_id}")
def delete_folder_session(folder_id: int, session_id: str, db: Session = Depends(get_db),
                          user: User = Depends(get_current_user)):
    get_folder_or_404(folder_id, user, db)
    return delete_session(db, user.id, folder_id, session_id)


@router.get("/history/global/")
def get_global_history(summaries: bool = False, session_id: Optional[str] = None,
                       db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return sessions(db, user.id, None, summaries, session_id)


@router.delete("/history/global/{session_id}")
def delete_global_session(session_id: str, db: Session = Depends(get_db),
                          user: User = Depends(get_current_user)):
    return delete_session(db, user.id, None, session_id)
