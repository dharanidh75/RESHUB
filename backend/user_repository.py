from sqlalchemy import select, delete
from sqlalchemy.orm import Session
from database import User, AuditLog


def by_uid(db: Session, uid: str):
    return db.scalar(select(User).where(User.firebase_uid == uid))


def email_taken(db: Session, email: str):
    return db.scalar(select(User.id).where(User.email == email)) is not None


def remove_user(db: Session, user: User):
    db.execute(delete(AuditLog).where(AuditLog.user_id == user.id))
    db.delete(user)
    db.flush()


def lock_user(db: Session, uid: str):
    return db.scalar(select(User).where(User.firebase_uid == uid)
                     .execution_options(populate_existing=True).with_for_update())
