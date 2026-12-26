import json

from fastapi import APIRouter, Depends, BackgroundTasks
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.auth import get_current_user, User
from app.routers.folder_access import get_folder_or_404
from app.db.session import get_db
from app.agents.graph import run_graph
from app.services.chat import events

router = APIRouter(tags=["chat"])


class ChatRequest(BaseModel):
    message: str = Field(min_length=1)
    session_id: str | None = Field(default=None, max_length=64)


def stream_chat(db, user, folder_id, body, background):
    identity = dict(id=user.id, username=user.username, unique_id=user.unique_id)
    stream = events(db.get_bind(), run_graph, identity, folder_id, body, background.add_task)

    async def encode():
        async for event in stream:
            yield "data: " + json.dumps(event) + "\n\n"

    return StreamingResponse(encode(), media_type="text/event-stream")


@router.post("/folders/{folder_id}/chat/")
def folder_chat(folder_id: int, body: ChatRequest, background: BackgroundTasks,
                db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    get_folder_or_404(folder_id, user, db)
    return stream_chat(db, user, folder_id, body, background)


@router.post("/chat/global/")
def global_chat(body: ChatRequest, background: BackgroundTasks,
                db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return stream_chat(db, user, None, body, background)
