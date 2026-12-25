from database import ChatHistory as Message
from history_repository import count_replies, delete_messages, recent, sessions as sessions
from transactions import transaction


def context_messages(db, user_id, folder_id, session_id, budget=4000):
    turns = []
    for role, text in recent(db, user_id, folder_id, session_id, 20):
        if turns and len(text) > budget:
            break
        turns.append({"role": role, "content": text[:budget]})
        budget -= len(text)
        if budget <= 0:
            break
    return list(reversed(turns))


def delete_session(db, user_id, folder_id, session_id):
    with transaction(db):
        delete_messages(db, user_id, folder_id, session_id)
    return {"status": "deleted"}


def save_turn(db, user_id, folder_id, session_id, question, answer, intent, sources):
    """Only return a batch for distillation after committing both messages."""
    batch = None
    with transaction(db):
        previous = count_replies(db, user_id, folder_id, session_id)
        title = " ".join(question.split())[:60] if not previous else None
        common = dict(user_id=user_id, folder_id=folder_id, session_id=session_id,
                      session_title=title, intent=intent)
        db.add_all([Message(**common, role="user", text=question, sources=0),
                    Message(**common, role="assistant", text=answer, sources=sources)])
        turn = previous + 1
        if turn % 5 == 0:
            db.flush()
            rows = recent(db, user_id, folder_id, session_id, 10)
            batch = ([dict(role=role, content=text[:2000]) for role, text in reversed(rows)],
                     f"scheduled-{turn-4}-{turn}")
    return batch
