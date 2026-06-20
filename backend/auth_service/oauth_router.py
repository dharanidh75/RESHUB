"""
auth_service/oauth_router.py
=============================
OAuth login endpoints for Google and GitHub.

Flow:
  1. Frontend links to GET /auth/google (or /auth/github)
  2. User is redirected to the provider's consent screen
  3. Provider redirects back to GET /auth/google/callback
  4. We exchange the code for user info, create/find User, issue JWT
  5. Redirect to frontend with token + username + user_id in query params
"""

import os
import uuid
import secrets
from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from database import get_db, User
from auth import create_access_token, hash_password
from auth_service.oauth_config import oauth

router = APIRouter(prefix="/auth", tags=["oauth"])

FRONTEND_URL = os.getenv("OAUTH_REDIRECT_BASE", "http://localhost:5173")


# ── Helpers ──────────────────────────────────────────────────────────────────

def _find_or_create_user(db: Session, email: str, name: str) -> User:
    """Find an existing user by email, or create a new one for OAuth logins."""
    user = db.query(User).filter(User.email == email).first()
    if user:
        return user

    # Ensure username uniqueness — append random suffix if taken
    base_name = name or email.split("@")[0]
    username = base_name
    while db.query(User).filter(User.username == username).first():
        username = f"{base_name}_{secrets.token_hex(3)}"

    user = User(
        username=username,
        email=email,
        hashed_pw=hash_password(secrets.token_urlsafe(32)),  # random pw — OAuth user
        unique_id=str(uuid.uuid4()),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def _issue_and_redirect(user: User) -> RedirectResponse:
    """Create a JWT and redirect to the frontend auth callback page."""
    token = create_access_token({"sub": str(user.id)})
    redirect_url = (
        f"{FRONTEND_URL}/auth/callback"
        f"?token={token}"
        f"&username={user.username}"
        f"&user_id={user.id}"
    )
    return RedirectResponse(url=redirect_url)


# ── Google ───────────────────────────────────────────────────────────────────

@router.get("/google")
async def google_login(request: Request):
    redirect_uri = request.url_for("google_callback")
    return await oauth.google.authorize_redirect(request, str(redirect_uri))


@router.get("/google/callback", name="google_callback")
async def google_callback(request: Request, db: Session = Depends(get_db)):
    token = await oauth.google.authorize_access_token(request)
    user_info = token.get("userinfo")
    if not user_info:
        user_info = await oauth.google.userinfo(token=token)

    email = user_info["email"]
    name = user_info.get("name", "") or user_info.get("given_name", "")
    user = _find_or_create_user(db, email, name)
    return _issue_and_redirect(user)


# ── GitHub ───────────────────────────────────────────────────────────────────

@router.get("/github")
async def github_login(request: Request):
    redirect_uri = request.url_for("github_callback")
    return await oauth.github.authorize_redirect(request, str(redirect_uri))


@router.get("/github/callback", name="github_callback")
async def github_callback(request: Request, db: Session = Depends(get_db)):
    token = await oauth.github.authorize_access_token(request)

    # Fetch user profile
    resp = await oauth.github.get("user", token=token)
    profile = resp.json()

    # GitHub may hide email — fetch from /user/emails
    email = profile.get("email")
    if not email:
        emails_resp = await oauth.github.get("user/emails", token=token)
        emails = emails_resp.json()
        primary = next((e for e in emails if e.get("primary")), None)
        email = primary["email"] if primary else emails[0]["email"]

    name = profile.get("name") or profile.get("login", "")
    user = _find_or_create_user(db, email, name)
    return _issue_and_redirect(user)
