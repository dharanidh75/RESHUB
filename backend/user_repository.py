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


def pending_ids(db: Session):
    return db.scalars(select(User.id).where(User.deletion_requested_at.is_not(None))
                      .order_by(User.deletion_requested_at)).all()


def pending_user(db: Session, user_id: int):
    return db.scalar(select(User).where(User.id == user_id, User.deletion_requested_at.is_not(None))
                     .execution_options(populate_existing=True).with_for_update(skip_locked=True))


def owned_folder_ids(db: Session, user_id: int):
    from database import Folder
    return db.scalars(select(Folder.id).where(Folder.user_id == user_id).with_for_update()).all()


def active_memory_owner(db: Session, key: str):
    return db.scalar(select(User.id).where(User.unique_id == key,
                     User.deletion_requested_at.is_(None)).with_for_update(read=True))
