"""
ResHub — routers/chat.py
========================
All LLM chat is now routed through the LangGraph agent (agents/graph.py).
- Chat results are streamed back to the client as deltas.
"""

import uuid
import json
import asyncio
import logging
from typing import Optional

from fastapi import APIRouter, Depends, BackgroundTasks
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session
from history_service import save_turn

from auth import get_current_user, User
from routers.folder_access import get_folder_or_404
from database import get_db
from rag.chroma_store import query_documents
from agents.graph import run_graph

router = APIRouter(tags=["chat"])


# ─────────────────────────────────────────────
# Schema
# ─────────────────────────────────────────────

class ChatRequest(BaseModel):
    message:    str
    session_id: Optional[str] = None


# ─────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────

def delta_event(token: str) -> str:
    return "data: " + json.dumps({"type": "delta", "text": token}) + "\n\n"


def _ensure_session(session_id: Optional[str]) -> str:
    return session_id or str(uuid.uuid4())


def _persist(background, result, *args):
    try:
        batch = save_turn(*args)
    except Exception:
        logging.exception("Unable to save conversation")
        return False
    if batch and result.get("distill"):
        background.add_task(result["distill"], *batch)
    return True


# ─────────────────────────────────────────────
# Folder-level chat
# ─────────────────────────────────────────────

@router.post("/folders/{folder_id}/chat/")
async def folder_chat(
    folder_id: int,
    body: ChatRequest,
    background: BackgroundTasks,
    db:   Session = Depends(get_db),
    user: User    = Depends(get_current_user),
):
    get_folder_or_404(folder_id, user, db)

    session_id = _ensure_session(body.session_id)

    async def event_generator():
        yield f"data: {json.dumps({'type': 'status', 'message': 'Retrieving project resources...'})}\n\n"
        await asyncio.sleep(0.01)
        chunks = await asyncio.to_thread(query_documents, folder_id, body.message, 5)
        rag_context = "\n\n---\n\n".join(chunks) if chunks else ""

        yield f"data: {json.dumps({'type': 'status', 'message': 'Processing intent...'})}\n\n"
        await asyncio.sleep(0.01)
        result = await asyncio.to_thread(run_graph, 
            user_message=body.message,
            user_unique_id=user.unique_id,
            username=user.username,
            db=db,
            user_id=user.id,
            session_id=session_id,
            folder_id=folder_id,
            rag_context=rag_context,
        )

        intent  = result["intent"]
        sources = len(chunks)

        if intent == "search":
            yield f"data: {json.dumps({'type': 'status', 'message': 'Searching the web...'})}\n\n"
        elif intent == "tool_call":
            yield f"data: {json.dumps({'type': 'status', 'message': 'Executing workspace tool...'})}\n\n"
        elif intent == "rag":
            yield f"data: {json.dumps({'type': 'status', 'message': 'Analyzing project resources...'})}\n\n"
        
        answer_acc = ""
        async for token in result["stream"]:
            if token:
                answer_acc += token
                yield delta_event(token)

        saved = _persist(background, result, db, user.id, folder_id, session_id, body.message, answer_acc, intent, sources)

        # Bubble up metadata + navigation info if necessary
        agent_result = result.get("agent_result") or {}
        nav_info = {}
        if isinstance(agent_result, dict) and agent_result.get("intent") == "navigate_folder":
            nav_info = {
                "intent": "navigate_folder",
                "folder_id": agent_result["folder_id"],
                "folder_name": agent_result["folder_name"]
            }

        metadata = {
            "type": "metadata",
            "saved": saved,
            "answer": answer_acc,
            "intent": nav_info.get("intent", intent),
            "folder_id": nav_info.get("folder_id"),
            "folder_name": nav_info.get("folder_name"),
            "session_id": session_id,
            "sources_used": sources,
        }
        yield f"data: {json.dumps(metadata)}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")


# ─────────────────────────────────────────────
# Global chat (home page — no folder context)
# ─────────────────────────────────────────────

@router.post("/chat/global/")
def global_chat(
    body: ChatRequest,
    background: BackgroundTasks,
    db:   Session = Depends(get_db),
    user: User    = Depends(get_current_user),
):
    session_id = _ensure_session(body.session_id)

    result = run_graph(
        user_message=body.message,
        user_unique_id=user.unique_id,
        username=user.username,
        db=db,
        user_id=user.id,
        session_id=session_id,
        folder_id=None,
        rag_context="",
    )

    intent = result["intent"]

    async def event_generator():
        answer_acc = ""
        async for token in result["stream"]:
            if token:
                answer_acc += token
                yield delta_event(token)

        saved = _persist(background, result, db, user.id, None, session_id, body.message, answer_acc, intent, 0)

        # Bubble up navigation payload when the graph resolves navigate_folder
        agent_result = result.get("agent_result") or {}
        nav_info = {}
        if isinstance(agent_result, dict) and agent_result.get("intent") == "navigate_folder":
            nav_info = {
                "intent": "navigate_folder",
                "folder_id": agent_result["folder_id"],
                "folder_name": agent_result["folder_name"]
            }

        metadata = {
            "type": "metadata",
            "saved": saved,
            "answer": answer_acc,
            "intent": nav_info.get("intent", intent),
            "folder_id": nav_info.get("folder_id"),
            "folder_name": nav_info.get("folder_name"),
            "session_id": session_id,
        }
        yield f"data: {json.dumps(metadata)}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")