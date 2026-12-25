"""Session reads, atomic chat writes and five-turn memory batches."""
from sqlalchemy import func, select
from database import ChatHistory as Message, Feedback
from item_service import transaction


def scope(user_id, folder_id):
    return (Message.user_id == user_id, Message.folder_id == folder_id)


def sessions(db, user_id, folder_id, summaries=False, session_id=None):
    filters = scope(user_id, folder_id)
    if session_id is not None:
        filters += (Message.session_id == session_id,)
    if summaries:
        grouped = select(
            Message.session_id, func.min(Message.id).label("first_id"),
            func.max(Message.id).label("last_id")
        ).where(*filters).group_by(Message.session_id).subquery()
        stmt = select(
            Message.session_id, Message.session_title, Message.created_at,
            func.substr(Message.text, 1, 40).label("preview")
        ).join(grouped, grouped.c.first_id == Message.id).order_by(grouped.c.last_id.desc())
        return [dict(row) for row in db.execute(stmt).mappings()]

    rows = db.scalars(select(Message).where(*filters).order_by(Message.id))
    result = {}
    for row in rows:
        entry = result.setdefault(row.session_id, dict(
            session_id=row.session_id, session_title=row.session_title,
            created_at=row.created_at, messages=[]))
        entry["messages"].append(dict(role=row.role, text=row.text, intent=row.intent))
        result[row.session_id] = result.pop(row.session_id)
    return list(reversed(result.values()))


def delete_session(db, user_id, folder_id, session_id):
    with transaction(db):
        filters = (*scope(user_id, folder_id), Message.session_id == session_id)
        ids = select(Message.id).where(*filters)
        db.query(Feedback).filter(Feedback.message_id.in_(ids)).delete(synchronize_session=False)
        db.query(Message).filter(*filters).delete(synchronize_session=False)
    return {"status": "deleted"}


def save_turn(db, user_id, folder_id, session_id, question, answer, intent, sources):
    """Only return a batch for distillation after committing both messages."""
    filters = (*scope(user_id, folder_id), Message.session_id == session_id)
    batch = None
    with transaction(db):
        previous = db.scalar(select(func.count(Message.id)).where(
            *filters, Message.role == "assistant"))
        title = " ".join(question.split())[:60] if not previous else None
        common = dict(user_id=user_id, folder_id=folder_id, session_id=session_id,
                      session_title=title, intent=intent)
        db.add_all([Message(**common, role="user", text=question, sources=0),
                    Message(**common, role="assistant", text=answer, sources=sources)])
        turn = previous + 1
        if turn % 5 == 0:
            db.flush()
            rows = db.execute(select(Message.role, Message.text).where(*filters)
                              .order_by(Message.id.desc()).limit(10)).all()
            batch = ([dict(role=role, content=text[:2000]) for role, text in reversed(rows)],
                     f"scheduled-{turn-4}-{turn}")
    return batch
