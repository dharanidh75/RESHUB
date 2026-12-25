from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from firebase_admin import auth
from sqlalchemy.orm import Session
from database import get_db, User
from user_service import resolve_user

security = HTTPBearer()


def verified_claims(credentials: HTTPAuthorizationCredentials = Depends(security)) -> dict:
    try:
        return auth.verify_id_token(credentials.credentials, check_revoked=True)
    except Exception as exc:
        raise HTTPException(401, "Could not validate credentials",
                            headers={"WWW-Authenticate": "Bearer"}) from exc


def get_current_user(claims: dict = Depends(verified_claims), db: Session = Depends(get_db)) -> User:
    return resolve_user(db, claims)
