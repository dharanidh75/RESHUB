"""
ResHub — routers/chat.py
========================
All LLM chat is now routed through the LangGraph agent (agents/graph.py).
- Chat results are streamed back to the client character-by-character.
"""

import uuid
import re
import json
import asyncio
import os
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session
from groq import Groq

from auth import get_current_user, User
from database import get_db, Folder, Note, ChatHistory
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

def _normalize(text: str) -> str:
    return re.sub(r'\b(a|an|the)\b\s*', '', text.lower()).strip()


def _ensure_session(session_id: Optional[str]) -> str:
    return session_id or str(uuid.uuid4())


def _generate_title(user_msg: str) -> str:
    try:
        client = Groq(api_key=os.getenv("GROQ_API_KEY"))
        response = client.chat.completions.create(
            model="qwen/qwen3.8-27b",
            messages=[
                {"role": "system", "content": "You are a helpful assistant that generates a short, relevant 3-5 word title for a chat conversation based on the user's first message. Do not use quotes, prefixes, or punctuation. Just return the title itself."},
                {"role": "user", "content": user_msg}
            ],
            temperature=0.7,
            max_tokens=15,
        )
        title = response.choices[0].message.content.strip().replace('"', '')
        return title[:195]
    except Exception as e:
        print(f"[Title Generation Error] {e}")
        return user_msg[:40]


def _save_history(db: Session, user_id: int, folder_id: Optional[int],
                  session_id: str, user_msg: str, answer: str, intent: str, sources: int):
    """Persist both turns to ChatHistory table."""
    try:
        existing = db.query(ChatHistory).filter(ChatHistory.session_id == session_id).first()
        session_title = None
        if not existing:
            session_title = _generate_title(user_msg)

        db.add(ChatHistory(
            user_id=user_id, folder_id=folder_id, session_id=session_id,
            session_title=session_title,
            role="user", text=user_msg, intent=intent, sources=0,
        ))
        db.add(ChatHistory(
            user_id=user_id, folder_id=folder_id, session_id=session_id,
            session_title=session_title,
            role="assistant", text=answer, intent=intent, sources=sources,
        ))
        db.commit()
    except Exception as e:
        print(f"[ChatHistory save error] {e}")


# ─────────────────────────────────────────────
# Folder-level chat
# ─────────────────────────────────────────────

@router.post("/folders/{folder_id}/chat/")
async def folder_chat(
    folder_id: int,
    body: ChatRequest,
    db:   Session = Depends(get_db),
    user: User    = Depends(get_current_user),
):
    folder = db.query(Folder).filter(Folder.id == folder_id, Folder.user_id == user.id, Folder.deleted_at.is_(None)).first()
    if not folder:
        raise HTTPException(404, "Folder not found")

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
            # Simulate smooth letter streaming since Gemini returns huge chunks
            chunk_size = 2
            for i in range(0, len(token), chunk_size):
                chars = token[i:i+chunk_size]
                answer_acc += chars
                yield f"data: {json.dumps({'type': 'chunk', 'text': answer_acc})}\n\n"
                await asyncio.sleep(0.01)

        _save_history(db, user.id, folder_id, session_id, body.message, answer_acc, intent, sources)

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
            # Simulate smooth letter streaming
            chunk_size = 2
            for i in range(0, len(token), chunk_size):
                chars = token[i:i+chunk_size]
                answer_acc += chars
                yield f"data: {json.dumps({'type': 'chunk', 'text': answer_acc})}\n\n"
                await asyncio.sleep(0.01)

        _save_history(db, user.id, None, session_id, body.message, answer_acc, intent, 0)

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
            "answer": answer_acc,
            "intent": nav_info.get("intent", intent),
            "folder_id": nav_info.get("folder_id"),
            "folder_name": nav_info.get("folder_name"),
            "session_id": session_id,
        }
        yield f"data: {json.dumps(metadata)}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")