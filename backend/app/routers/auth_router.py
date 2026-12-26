from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.models import User
from app.db.session import get_db
from app.core.auth import get_current_user, verified_claims
from app.schemas.profile import ProfileResponse, ProfileUpdate
from app.integrations.storage import save_picture
from app.services import user as user_service

router = APIRouter(prefix="/auth", tags=["auth"])


@router.get("/me")
def get_me(current_user: User = Depends(get_current_user)) -> ProfileResponse:
    return user_service.profile(current_user)


@router.put("/me")
def update_me(body: ProfileUpdate, db: Session = Depends(get_db),
              current_user: User = Depends(get_current_user)) -> ProfileResponse:
    return user_service.rename(db, current_user, body.name)


@router.post("/profile-pic")
def upload_profile_pic(file: UploadFile = File(...), current_user: User = Depends(get_current_user)):
    save_picture(file.file, user_service.picture_path(current_user.id))
    return {"message": "Profile picture updated", "url": f"/auth/profile-pic/{current_user.id}"}


@router.get("/profile-pic/{user_id}")
def get_profile_pic(user_id: int):
    path = user_service.picture_path(user_id)
    if not path.is_file():
        raise HTTPException(404, "Profile picture not found")
    return FileResponse(path, media_type="image/png", headers={"X-Content-Type-Options": "nosniff"})


@router.delete("/profile-pic")
def delete_profile_pic(current_user: User = Depends(get_current_user)):
    user_service.picture_path(current_user.id).unlink(missing_ok=True)
    return {"message": "Profile picture removed"}


@router.post("/delete-account")
def delete_account(db: Session = Depends(get_db), current_user: User = Depends(get_current_user),
                   claims: dict = Depends(verified_claims)):
    user_service.delete_account(db, current_user, claims)
    return {"message": "Account deleted successfully"}
