from sqlalchemy import select, func, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from app.models import ChatHistory as Message, Conversation as Chat, Feedback, User


def scope(model, user_id, folder_id, session_id):
    return (model.user_id == user_id, model.folder_id == folder_id, model.session_id == session_id)


def conversation(db, user_id, folder_id, session_id, lock=False):
    stmt = select(Chat).where(*scope(Chat, user_id, folder_id, session_id))
    return db.scalar(stmt.with_for_update().execution_options(populate_existing=True) if lock else stmt)


def append_turn(db, user_id, folder_id, session_id, question, answer, intent, sources, chunk_ids=None):
    keys = dict(user_id=user_id, folder_id=folder_id, session_id=session_id)
    insert = sqlite_insert if db.get_bind().dialect.name == "sqlite" else pg_insert
    db.execute(insert(Chat).values(**keys, title=" ".join(question.split())[:60],
                                   first_id=0, last_id=0, turns=0, checkpoint=0).on_conflict_do_nothing())
    chat = conversation(db, user_id, folder_id, session_id, lock=True)
    first = Message(**keys, role="user", text=question, sources=0, intent=intent)
    last = Message(**keys, role="assistant", text=answer, sources=sources, intent=intent, source_chunk_ids=chunk_ids)
    db.add_all([first, last])
    db.flush()
    chat.first_id = chat.first_id or first.id
    chat.last_id = last.id
    chat.turns += 1
    return chat


def sessions(db, user_id, folder_id, summaries=False, session_id=None, before=None, limit=None, q=None):
    stmt = select(Chat.session_id, Chat.title.label("session_title"), Message.created_at,
                  func.substr(Message.text, 1, 40).label("preview"), Chat.last_id.label("cursor")
                  ).join(Message, Chat.first_id == Message.id).where(
                      Chat.user_id == user_id, Chat.folder_id == folder_id)
    if session_id is not None:
        stmt = stmt.where(Chat.session_id == session_id)
    if before is not None:
        stmt = stmt.where(Chat.last_id < before)
    if q:
        stmt = stmt.where(Chat.title.icontains(q, autoescape=True) |
                          Message.text.icontains(q, autoescape=True))
    rows = [dict(r) for r in db.execute(stmt.order_by(Chat.last_id.desc()).limit(limit)).mappings()]
    if summaries or not rows:
        return rows
    lookup = {r["session_id"]: r for r in rows}
    for row in rows:
        row["messages"] = []
    messages = select(Message.session_id, Message.role, Message.text, Message.intent).where(
        Message.user_id == user_id, Message.folder_id == folder_id)
    if session_id is not None or before is not None or limit is not None or q:
        messages = messages.where(Message.session_id.in_(lookup))
    for sid, role, text, intent in db.execute(messages.order_by(Message.id)):
        if sid in lookup:
            lookup[sid]["messages"].append(dict(role=role, text=text, intent=intent))
    return rows


def delete_messages(db, user_id, folder_id, session_id):
    chat = conversation(db, user_id, folder_id, session_id, lock=True)
    filters = scope(Message, user_id, folder_id, session_id)
    ids = select(Message.id).where(*filters)
    db.query(Feedback).filter(Feedback.message_id.in_(ids)).delete(synchronize_session=False)
    db.query(Message).filter(*filters).delete(synchronize_session=False)
    if chat:
        db.delete(chat)


def recent(db, user_id, folder_id, session_id, limit):
    return db.execute(select(Message.role, func.substr(Message.text, 1, 4000)).where(
        *scope(Message, user_id, folder_id, session_id)
    ).order_by(Message.id.desc()).limit(limit)).all()


def publish(db, keys, claim, summary):
    return db.execute(update(Chat).where(*scope(Chat, *keys), Chat.claim == claim).values(
        summary=summary, checkpoint=Chat.checkpoint + 5, claim=None, claimed_at=None)).rowcount


def pending_batch(db, keys, previous, turns):
    # Skip newer turns when replaying a failed batch. Legacy history can contain unpaired messages.
    rows = db.execute(select(Message.role, func.substr(Message.text, 1, 800))
                      .where(*scope(Message, *keys)).order_by(Message.id.desc())
                      .offset((turns - previous - 5) * 2).limit(10)).all()
    return reversed(rows)

def release(db, keys, claim):
    db.execute(update(Chat).where(*scope(Chat, *keys), Chat.claim == claim)
               .values(claim=None, claimed_at=None))

def claim_active(db, keys, claim):
    return db.scalar(select(Chat.id).join(User, User.id == Chat.user_id).where(
        *scope(Chat, *keys), Chat.claim == claim, User.deletion_requested_at.is_(None))) is not None
