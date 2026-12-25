import logging
import time
from uuid import uuid4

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
        if not user.unique_id:
            with transaction(db):
                user = repo.lock_user(db, uid)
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
        if user is None:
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


def delete_account(db: Session, user: User, claims: dict, delete_identity):
    age = time.time() - claims.get("auth_time", 0)
    if claims.get("uid") != user.firebase_uid or not 0 <= age <= 300:
        raise ServiceError(401, "Recent authentication required. Please re-authenticate.")
    path = picture_path(user.id)
    uid = user.firebase_uid
    with transaction(db):
        repo.remove_user(db, user)
        try:
            delete_identity(uid)
        except Exception as exc:
            raise ServiceError(503, "Identity deletion failed. Please retry.") from exc
    try:
        path.unlink(missing_ok=True)
    except OSError:
        logging.error("profile_picture_cleanup_failed")
