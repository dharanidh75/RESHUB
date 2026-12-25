import logging
import time
from uuid import uuid4
from datetime import datetime, timezone
from account_cleanup import purge_data, delete_identity as remove_identity

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from database import User
from errors import ServiceError
from profile_schemas import ProfileResponse
from settings import PROFILE_ROOT
from transactions import transaction
import user_repository as repo


def resolve_user(db: Session, claims: dict) -> User:
    uid = claims.get("uid")
    if not uid:
        raise ServiceError(401, "Invalid identity")
    user = repo.by_uid(db, uid)
    if user is not None:
        if user.deletion_requested_at is not None:
            raise ServiceError(409, "Account deletion is pending.")
        if not user.unique_id:
            with transaction(db):
                user = repo.lock_user(db, uid)
                if user is None or user.deletion_requested_at is not None:
                    raise ServiceError(409, "Account unavailable.")
                if not user.unique_id:
                    user.unique_id = str(uuid4())
        return user
    email = claims.get("email") or f"{uid}@github-private.local"
    # Never transfer an existing account based on an email claim alone.
    if repo.email_taken(db, email):
        raise ServiceError(409, "Sign in with the original account or request verified account linking.")
    if len(email) > 150:
        raise ServiceError(422, "Email exceeds supported length")
    name = claims.get("name") or (email.split("@")[0] if claims.get("email") else f"user_{uid[:6]}")
    try:
        with transaction(db):
            user = User(firebase_uid=uid, username=name[:100], email=email, unique_id=str(uuid4()))
            db.add(user)
    except IntegrityError as exc:
        user = repo.by_uid(db, uid)
        if user is None or user.deletion_requested_at is not None:
            raise ServiceError(409, "Account registration conflict") from exc
    return user


def picture_path(user_id: int):
    return PROFILE_ROOT / f"{user_id}.png"


def profile(user: User):
    url = f"/auth/profile-pic/{user.id}" if picture_path(user.id).is_file() else None
    return ProfileResponse(id=user.id, name=user.username, email=user.email, profile_pic_url=url)


def rename(db: Session, user: User, name: str | None):
    with transaction(db):
        if name is not None:
            if not name.strip():
                raise ServiceError(422, "Enter a name")
            user.username = name.strip()
        return profile(user)


def finish_deletion(db: Session, user_id: int, delete_identity, purge=purge_data) -> bool:
    # The marker was committed separately. A crash here leaves a resumable job.
    with transaction(db):
        user = repo.pending_user(db, user_id)
        if user is None:
            return False
        folders = repo.owned_folder_ids(db, user_id)
        uid, memory_id = user.firebase_uid, user.unique_id
        repo.remove_user(db, user)
        delete_identity(uid)
        purge(user_id, memory_id, folders)
    return True


def delete_account(db: Session, user: User, claims: dict, delete_identity=remove_identity, purge=purge_data):
    age = time.time() - claims.get("auth_time", 0)
    uid, user_id = user.firebase_uid, user.id
    if not uid or claims.get("uid") != uid or not 0 <= age <= 300:
        raise ServiceError(401, "Recent authentication required. Please re-authenticate.")
    with transaction(db):
        locked = repo.lock_user(db, uid)
        if locked is None or locked.id != user_id:
            raise ServiceError(409, "Account unavailable.")
        if locked.deletion_requested_at is None:
            locked.deletion_requested_at = datetime.now(timezone.utc).replace(tzinfo=None)
    try:
        if finish_deletion(db, user_id, delete_identity, purge):
            return
    except Exception as exc:
        logging.error("account_cleanup_pending error=%s", type(exc).__name__)
    raise ServiceError(503, "Deletion accepted. Cleanup is pending and will retry automatically.")


def retry_pending(factory, delete_identity, purge=purge_data):
    with factory() as db:
        ids = repo.pending_ids(db)
    for user_id in ids:
        try:
            with factory() as db:
                finish_deletion(db, user_id, delete_identity, purge)
        except Exception as exc:
            logging.error("account_cleanup_retry_failed error=%s", type(exc).__name__)


def memory_context(db, key, provider, message):
    if not key or repo.active_memory_owner(db, key) is None:
        return ""
    return provider(key).hybrid_retrieve(message)


def distill_if_active(key, distill, *batch):
    from database import SessionLocal
    with SessionLocal() as db:
        if key and repo.active_memory_owner(db, key) is not None:
            distill(*batch)
