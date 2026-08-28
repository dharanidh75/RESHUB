from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import func
from typing import Optional

from database import get_db, ChatHistory, Folder
from auth import get_current_user, User

router = APIRouter(tags=["history"])

def _group_sessions(history_records):
    # Group by session_id in python to ensure we have the full messages
    sessions = {}
    for r in history_records:
        if r.session_id not in sessions:
            sessions[r.session_id] = {
                "session_id": r.session_id,
                "session_title": r.session_title,
                "created_at": r.created_at,
                "messages": []
            }
        sessions[r.session_id]["messages"].append({
            "role": r.role,
            "text": r.text,
            "intent": r.intent
        })
    
    # Sort sessions by created_at descending (newest first)
    sorted_sessions = sorted(sessions.values(), key=lambda x: x["created_at"], reverse=True)
    return sorted_sessions


@router.get("/folders/{folder_id}/history/")
def get_folder_history(
    folder_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    folder = db.query(Folder).filter(Folder.id == folder_id, Folder.user_id == user.id).first()
    if not folder:
        raise HTTPException(404, "Folder not found")
        
    records = db.query(ChatHistory).filter(
        ChatHistory.user_id == user.id,
        ChatHistory.folder_id == folder_id
    ).order_by(ChatHistory.created_at.asc()).all()
    
    return _group_sessions(records)


@router.delete("/folders/{folder_id}/history/{session_id}")
def delete_folder_session(
    folder_id: int,
    session_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    folder = db.query(Folder).filter(Folder.id == folder_id, Folder.user_id == user.id).first()
    if not folder:
        raise HTTPException(404, "Folder not found")
        
    db.query(ChatHistory).filter(
        ChatHistory.user_id == user.id,
        ChatHistory.folder_id == folder_id,
        ChatHistory.session_id == session_id
    ).delete()
    db.commit()
    return {"status": "deleted"}


@router.get("/history/global/")
def get_global_history(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    records = db.query(ChatHistory).filter(
        ChatHistory.user_id == user.id,
        ChatHistory.folder_id.is_(None)
    ).order_by(ChatHistory.created_at.asc()).all()
    
    return _group_sessions(records)


@router.delete("/history/global/{session_id}")
def delete_global_session(
    session_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    db.query(ChatHistory).filter(
        ChatHistory.user_id == user.id,
        ChatHistory.folder_id.is_(None),
        ChatHistory.session_id == session_id
    ).delete()
    db.commit()
    return {"status": "deleted"}
