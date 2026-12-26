"""Stream graph output without retaining a request-scoped database session."""
import asyncio
import logging
from uuid import uuid4
from sqlalchemy.orm import Session

from app.services.history import save_turn, summarize

logger = logging.getLogger(__name__)


def persist(engine, *args):
    with Session(engine) as session:
        return save_turn(session, *args)


async def events(engine, runner, user, folder_id, body, schedule):
    sid = body.session_id or str(uuid4())
    yield {"type": "status", "message": "Processing intent..."}

    def prepare():
        with Session(engine) as db:
            return runner(user_message=body.message, user_unique_id=user["unique_id"],
                          username=user["username"], db=db, user_id=user["id"],
                          session_id=sid, folder_id=folder_id, rag_context="")

    parts = []
    try:
        result = await asyncio.to_thread(prepare)
        intent = result["intent"]
        chunk_ids = [p.key for p in result.get("context_docs", [])]
        sources = len(chunk_ids)
        async for token in result["stream"]:
            if token:
                parts.append(token)
                yield {"type": "delta", "text": token}
    except Exception as exc:
        logger.error("chat_failed error=%s", type(exc).__name__)
        result, intent, sources = {}, "error", 0
        parts.append("Unable to finish this response. Please retry.")
        yield {"type": "delta", "text": parts[-1]}

    answer = "".join(parts)
    saved = False
    if intent != "error":
        try:
            batch = await asyncio.to_thread(persist, engine, user["id"], folder_id, sid,
                                            body.message, answer, intent, sources, chunk_ids or None)
            saved = True
            if batch and result.get("distill"):
                schedule(summarize, engine, result["distill"], *batch)
        except Exception as exc:
            logger.error("chat_persistence_failed error=%s", type(exc).__name__)
    tool = result.get("agent_result") or {}
    nav = tool if tool.get("intent") == "navigate_folder" else {}
    metadata = dict(type="metadata", saved=saved, answer=answer, intent=nav.get("intent", intent),
                    folder_id=nav.get("folder_id"), folder_name=nav.get("folder_name"), session_id=sid)
    if folder_id is not None:
        metadata.update(sources_used=sources, summary_saved=bool(tool.get("summary_saved")))
    yield metadata
