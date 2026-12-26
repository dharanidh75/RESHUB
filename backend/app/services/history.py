from datetime import datetime, timedelta, timezone
from uuid import uuid4
import json
import logging

from sqlalchemy.orm import Session
from app.repositories import history as repo
from app.repositories.history import sessions as sessions
from app.schemas.history import Memory
from app.core.errors import ServiceError
from app.db.transactions import transaction
from app.core.settings import MODEL
from app.agents.prompts import CONVERSATION_SUMMARY


def clip(text, budget):
    # UTF-8 bytes conservatively bound byte-level tokenizer cost, including non-Latin text.
    return text.encode("utf-8")[:max(0, budget)].decode("utf-8", errors="ignore")


def context_messages(db, user_id, folder_id, session_id, budget=4000):
    turns = []
    for role, text in repo.recent(db, user_id, folder_id, session_id, 20):
        content = clip(text, budget - 8)
        if not content:
            break
        turns.append({"role": role, "content": content})
        budget -= len(content.encode()) + 8
    return list(reversed(turns))


def delete_session(db, user_id, folder_id, session_id):
    with transaction(db):
        repo.delete_messages(db, user_id, folder_id, session_id)
    return {"status": "deleted"}


def change(db, keys, title=None):
    with transaction(db):
        chat = repo.conversation(db, *keys, lock=True)
        if chat is None:
            raise ServiceError(404, "Conversation unavailable")
        if title is None:
            chat.claim = chat.claimed_at = None
            chat.summary = None
            chat.checkpoint = chat.turns
        else:
            chat.title = title
        return {"session_title": chat.title}


def memory(db, *keys, required=False):
    chat = repo.conversation(db, *keys)
    if required and chat is None:
        raise ServiceError(404, "Conversation unavailable")
    return (chat.summary or "") if chat else ""


def save_turn(db, user_id, folder_id, session_id, question, answer, intent, sources, chunk_ids=None):
    keys = (user_id, folder_id, session_id)
    with transaction(db):
        chat = repo.append_turn(db, *keys, question, answer, intent, sources, chunk_ids)
        if chat.turns - chat.checkpoint < 5:
            return None
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        if chat.claimed_at and now - chat.claimed_at < timedelta(minutes=3):
            return None
        chat.claim, chat.claimed_at = str(uuid4()), now
        rows = repo.pending_batch(db, keys, chat.checkpoint, chat.turns)
        messages = [dict(role=role, content=clip(text, 800)) for role, text in rows]
        return messages, keys, chat.claim, chat.summary or ""


def summarize(engine, complete, messages, keys, claim, prior):
    try:
        with Session(engine) as db:
            if not repo.claim_active(db, keys, claim):
                return
        response = complete(model=MODEL, temperature=0, max_tokens=500,
                            response_format={"type": "json_object"}, messages=[
                                {"role": "system", "content": CONVERSATION_SUMMARY},
                                {"role": "user", "content": json.dumps(
                                    {"previous": prior, "messages": messages}, ensure_ascii=False)}])
        result = Memory.model_validate_json(response.choices[0].message.content)
        with Session(engine) as db, transaction(db):
            repo.publish(db, keys, claim, result.summary)
    except Exception as exc:
        logging.warning("conversation_summary_failed error=%s", type(exc).__name__)

        try:
            with Session(engine) as db, transaction(db):
                repo.release(db, keys, claim)
        except Exception:
            logging.warning("summary_claim_will_expire")
