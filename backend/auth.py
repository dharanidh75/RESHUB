import os
import threading
import uuid
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from cachetools import TTLCache
from sqlalchemy.orm import Session
from database import get_db, User
from firebase_admin import auth

security = HTTPBearer()

# ── User cache ────────────────────────────────────────────────────────────────
_user_profile_cache: TTLCache = TTLCache(maxsize=500, ttl=300)
_cache_lock = threading.Lock()

class CachedUser:
    def __init__(self, data: dict):
        self.__dict__.update(data)

def _get_cached_user(firebase_uid: str, db: Session) -> User | dict | None:
    with _cache_lock:
        cached_data = _user_profile_cache.get(firebase_uid)

    if cached_data is not None:
        if cached_data is False:
            return None
        return cached_data

    user = db.query(User).filter(User.firebase_uid == firebase_uid).first()
    
    with _cache_lock:
        if user:
            _user_profile_cache[firebase_uid] = {
                "id": user.id,
                "firebase_uid": user.firebase_uid,
                "username": user.username,
                "email": user.email,
                "unique_id": user.unique_id,
                "bio": getattr(user, "bio", None)
            }
            return user
        else:
            _user_profile_cache[firebase_uid] = False
            return None

def invalidate_user_cache(firebase_uid: str):
    with _cache_lock:
        _user_profile_cache.pop(firebase_uid, None)


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db),
) -> User | CachedUser:
    token = credentials.credentials
    auth_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    
    try:
        # Verify the Firebase ID token
        decoded_token = auth.verify_id_token(token)
        firebase_uid = decoded_token.get("uid")
        email = decoded_token.get("email")
        
        if email:
            name = decoded_token.get("name") or email.split('@')[0]
        else:
            # Fallback for GitHub users with private emails
            email = f"{firebase_uid}@github-private.local"
            name = decoded_token.get("name") or f"user_{firebase_uid[:6]}"
    except Exception as e:
        print(f"Firebase token verification failed: {e}")
        raise auth_exception

    user = _get_cached_user(firebase_uid, db)
    
    # Auto-Sync: If user holds a valid Firebase token but isn't in DB, create them!
    if user is None:
        try:
            # Check if email exists to avoid unique constraint violation if they somehow changed firebase_uid
            existing_user = db.query(User).filter(User.email == email).first()
            if existing_user:
                existing_user.firebase_uid = firebase_uid
                db.commit()
                db.refresh(existing_user)
                user = existing_user
            else:
                user = User(
                    firebase_uid=firebase_uid,
                    username=name,
                    email=email,
                    unique_id=str(uuid.uuid4())
                )
                db.add(user)
                db.commit()
                db.refresh(user)
            
            # Cache the newly synced user
            with _cache_lock:
                _user_profile_cache[firebase_uid] = {
                    "id": user.id,
                    "firebase_uid": user.firebase_uid,
                    "username": user.username,
                    "email": user.email,
                    "unique_id": user.unique_id,
                    "bio": getattr(user, "bio", None)
                }
        except Exception as e:
            print(f"Failed to auto-sync Firebase user to DB: {e}")
            raise auth_exception
            
    if isinstance(user, dict):
        return CachedUser(user)
        
    return user