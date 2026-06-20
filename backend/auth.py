import os
import threading
from datetime import datetime, timedelta
from dotenv import load_dotenv
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
import bcrypt
from cachetools import TTLCache
from sqlalchemy.orm import Session
from database import get_db, User

load_dotenv()

SECRET_KEY     = os.getenv("SECRET_KEY", "changeme")
ALGORITHM      = os.getenv("ALGORITHM", "HS256")
EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", 10080))

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")

# ── User cache ────────────────────────────────────────────────────────────────
# Cache only the user's base payload fields (id, username, email, bio) as a dict.
# This achieves a TRUE zero-DB-hit cache for protected routes while cleanly 
# bypassing DetachedInstanceError.
_user_profile_cache: TTLCache = TTLCache(maxsize=500, ttl=300)
_cache_lock = threading.Lock()


class CachedUser:
    """
    A lightweight wrapper that acts like an object.
    Allows dict keys to be read as attributes (e.g., user.id instead of user['id']).
    """
    def __init__(self, data: dict):
        self.__dict__.update(data)


def _get_cached_user(user_id: int, db: Session) -> User | dict | None:
    """
    Returns a cached dictionary representing the user if present.
    If missing, fetches from DB, caches a clean dictionary, and returns the ORM object.
    """
    with _cache_lock:
        cached_data = _user_profile_cache.get(user_id)

    if cached_data is not None:
        if cached_data is False:
            return None
        return cached_data

    user = db.query(User).filter(User.id == user_id).first()
    
    with _cache_lock:
        if user:
            # ── ADDED unique_id HERE ──────────────────────────────────────────
            _user_profile_cache[user_id] = {
                "id": user.id,
                "username": user.username,
                "email": user.email,
                "unique_id": user.unique_id,  # <-- Added this so chat.py stops crashing!
                "bio": getattr(user, "bio", None)
            }
            return user
        else:
            _user_profile_cache[user_id] = False
            return None

def invalidate_user_cache(user_id: int):
    """Call this after any profile update so stale data isn't served."""
    with _cache_lock:
        _user_profile_cache.pop(user_id, None)


# ── Password hashing ──────────────────────────────────────────────────────────
_BCRYPT_ROUNDS = 10


def hash_password(password: str) -> str:
    return bcrypt.hashpw(
        password.encode("utf-8"),
        bcrypt.gensalt(rounds=_BCRYPT_ROUNDS)
    ).decode("utf-8")


def verify_password(plain: str, hashed: str) -> bool:
    # Safe check: if user signed up via OAuth, hashed_pw might be empty or null
    if not hashed:
        return False
    return bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))


# ── JWT ───────────────────────────────────────────────────────────────────────

def create_access_token(data: dict) -> str:
    to_encode = data.copy()
    expire = datetime.utcnow() + timedelta(minutes=EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)


def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> User | CachedUser:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        user_id: str = payload.get("sub")
        if user_id is None:
            raise credentials_exception
    except JWTError:
        raise credentials_exception

    user = _get_cached_user(int(user_id), db)
    if user is None:
        raise credentials_exception
        
    # If it's a dict coming from the TTL cache, wrap it to safely support dot-notation attribute access
    if isinstance(user, dict):
        return CachedUser(user)
        
    return user