import os
import time
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session
from database import get_db, User
from auth import get_current_user, invalidate_user_cache
import firebase_admin
from firebase_admin import auth as firebase_auth
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

router = APIRouter(prefix="/auth", tags=["auth"])
security = HTTPBearer()

UPLOAD_DIR = os.getenv("UPLOADS_DIR", "./data/uploads")


class ProfileResponse(BaseModel):
    id: int
    name: str
    email: str
    profile_pic_url: Optional[str] = None

    class Config:
        from_attributes = True


class ProfileUpdate(BaseModel):
    name: Optional[str] = None


@router.get("/me", response_model=ProfileResponse)
def get_me(current_user: User = Depends(get_current_user)):
    profile_pic_path = os.path.join(UPLOAD_DIR, "profiles", f"{current_user.id}.png")
    profile_pic_url = f"/auth/profile-pic/{current_user.id}" if os.path.exists(profile_pic_path) else None

    # No DB hit here — get_current_user now serves from cache
    return ProfileResponse(
        id=current_user.id,
        name=current_user.username,
        email=current_user.email,
        profile_pic_url=profile_pic_url,
    )


@router.put("/me", response_model=ProfileResponse)
def update_me(
    body: ProfileUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    db_user = db.query(User).filter(User.id == current_user.id).first()
    if not db_user:
        raise HTTPException(status_code=404, detail="User not found")

    if body.name is not None:
        db_user.username = body.name
    db.commit()
    db.refresh(db_user)

    # Bust the cache so next request fetches the updated row
    invalidate_user_cache(db_user.firebase_uid)

    profile_pic_path = os.path.join(UPLOAD_DIR, "profiles", f"{db_user.id}.png")
    profile_pic_url = f"/auth/profile-pic/{db_user.id}" if os.path.exists(profile_pic_path) else None

    return ProfileResponse(
        id=db_user.id,
        name=db_user.username,
        email=db_user.email,
        profile_pic_url=profile_pic_url,
    )


# ── Profile Picture ─────────────────────────────────────────────────────────
@router.post("/profile-pic")
async def upload_profile_pic(file: UploadFile = File(...), current_user: User = Depends(get_current_user)):
    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in [".jpg", ".jpeg", ".png", ".gif", ".webp"]:
        raise HTTPException(status_code=400, detail="Invalid image format")
        
    profiles_dir = os.path.join(UPLOAD_DIR, "profiles")
    os.makedirs(profiles_dir, exist_ok=True)
    
    # Always save as PNG for simplicity, or keep original. We'll save as .png to match logic
    file_path = os.path.join(profiles_dir, f"{current_user.id}.png")
    
    contents = await file.read()
    if len(contents) > 5 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="File too large (max 5MB)")
        
    with open(file_path, "wb") as f:
        f.write(contents)
        
    return {"message": "Profile picture updated", "url": f"/auth/profile-pic/{current_user.id}"}

@router.get("/profile-pic/{user_id}")
def get_profile_pic(user_id: int):
    file_path = os.path.join(UPLOAD_DIR, "profiles", f"{user_id}.png")
    if os.path.exists(file_path):
        return FileResponse(file_path, media_type="image/png")
    raise HTTPException(status_code=404, detail="Profile picture not found")

@router.delete("/profile-pic")
def delete_profile_pic(current_user: User = Depends(get_current_user)):
    file_path = os.path.join(UPLOAD_DIR, "profiles", f"{current_user.id}.png")
    if os.path.exists(file_path):
        try:
            os.remove(file_path)
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Could not delete file: {e}")
    invalidate_user_cache(current_user.firebase_uid)
    return {"message": "Profile picture removed"}


@router.post("/delete-account")
def delete_account(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    credentials: HTTPAuthorizationCredentials = Depends(security),
):
    token = credentials.credentials
    try:
        decoded_token = firebase_auth.verify_id_token(token)
        auth_time = decoded_token.get("auth_time", 0)
        
        # Enforce that authentication happened within the last 5 minutes (300 seconds)
        if time.time() - auth_time > 300:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED, 
                detail="Recent authentication required. Please re-authenticate."
            )
            
    except firebase_auth.InvalidIdTokenError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")
        
    user = db.query(User).filter(User.id == current_user.id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
        
    # Delete profile picture if exists
    file_path = os.path.join(UPLOAD_DIR, "profiles", f"{user.id}.png")
    if os.path.exists(file_path):
        try:
            os.remove(file_path)
        except Exception:
            pass
            
    try:
        # Delete user from Firebase Auth
        if user.firebase_uid:
            firebase_auth.delete_user(user.firebase_uid)
    except Exception as e:
        print(f"Failed to delete Firebase user: {e}")
        # Proceed with local deletion even if firebase fails, or handle appropriately
            
    db.delete(user)
    db.commit()
    invalidate_user_cache(user.firebase_uid)
    return {"message": "Account deleted successfully"}