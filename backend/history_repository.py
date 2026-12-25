from sqlalchemy import func, select
from database import ChatHistory as Message, Feedback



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


def delete_messages(db, user_id, folder_id, session_id):
    filters = (*scope(user_id, folder_id), Message.session_id == session_id)
    ids = select(Message.id).where(*filters)
    db.query(Feedback).filter(Feedback.message_id.in_(ids)).delete(synchronize_session=False)
    db.query(Message).filter(*filters).delete(synchronize_session=False)


def count_replies(db, user_id, folder_id, session_id):
    return db.scalar(select(func.count(Message.id)).where(
        *scope(user_id, folder_id), Message.session_id == session_id, Message.role == "assistant"))


def recent(db, user_id, folder_id, session_id, limit):
    return db.execute(select(Message.role, Message.text).where(
        *scope(user_id, folder_id), Message.session_id == session_id
    ).order_by(Message.id.desc()).limit(limit)).all()
