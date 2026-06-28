import os
import time
import random
import threading
import uuid
import urllib.request
import urllib.error
import json
from typing import Dict, Tuple, Optional
from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File
from fastapi.responses import FileResponse
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from pydantic import BaseModel, EmailStr
from database import get_db, User
from auth import hash_password, verify_password, create_access_token, get_current_user, invalidate_user_cache

router = APIRouter(prefix="/auth", tags=["auth"])

UPLOAD_DIR = os.getenv("UPLOADS_DIR", "./data/uploads")

# ── OTP Stores ────────────────────────────────────────────────────────────
# Maps email -> (otp, expiry_timestamp)
password_otp_store: Dict[str, Tuple[str, float]] = {}
# Maps user_id -> (otp, new_email, expiry_timestamp)
email_otp_store: Dict[int, Tuple[str, str, float]] = {}
otp_lock = threading.Lock()

def generate_otp() -> str:
    return str(random.randint(100000, 999999))

def send_otp_email(email: str, otp: str, purpose: str):
    """Send OTP via Gmail SMTP."""
    smtp_user = os.getenv("SMTP_USER", "")
    smtp_pass = os.getenv("SMTP_PASS", "")

    if not smtp_user or not smtp_pass:
        raise RuntimeError("SMTP_USER or SMTP_PASS is not set in environment.")

    # ── Professional HTML email template ─────────────────────────────────────
    html_body = f"""\
<!DOCTYPE html>
<html lang="en">
<head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1"></head>
<body style="margin:0;padding:0;background:#f2f6f9;font-family:'Segoe UI',Arial,sans-serif;">
  <table width="100%" cellpadding="0" cellspacing="0" style="background:#f2f6f9;padding:40px 0;">
    <tr><td align="center">
      <table width="560" cellpadding="0" cellspacing="0"
             style="background:#ffffff;border-radius:16px;overflow:hidden;
                    box-shadow:0 4px 24px rgba(0,0,0,0.08);max-width:560px;width:100%;">

        <!-- Header -->
        <tr>
          <td style="background:linear-gradient(135deg,#2b6777 0%,#52ab98 100%);
                     padding:32px 40px;text-align:center;">
            <h1 style="margin:0;color:#ffffff;font-size:26px;font-weight:700;
                       letter-spacing:0.5px;">ResHub</h1>
            <p style="margin:6px 0 0;color:rgba(255,255,255,0.80);font-size:13px;
                      letter-spacing:1px;text-transform:uppercase;">{purpose}</p>
          </td>
        </tr>

        <!-- Body -->
        <tr>
          <td style="padding:36px 40px 28px;">
            <p style="margin:0 0 10px;font-size:15px;color:#334155;line-height:1.6;">
              Hi there,
            </p>
            <p style="margin:0 0 28px;font-size:15px;color:#334155;line-height:1.6;">
              We received a request to verify your identity for
              <strong style="color:#2b6777;">{purpose}</strong> on your ResHub account.
              Use the one-time code below to continue:
            </p>

            <!-- OTP Box -->
            <table width="100%" cellpadding="0" cellspacing="0">
              <tr>
                <td align="center"
                    style="background:#f0f7f9;border:2px dashed #2b6777;
                           border-radius:12px;padding:28px 16px;">
                  <p style="margin:0 0 6px;font-size:12px;color:#64748b;
                             letter-spacing:2px;text-transform:uppercase;font-weight:600;">
                    Verification Code
                  </p>
                  <p style="margin:0;font-size:42px;font-weight:800;
                             letter-spacing:10px;color:#2b6777;font-family:monospace;">
                    {otp}
                  </p>
                </td>
              </tr>
            </table>

            <p style="margin:28px 0 0;font-size:13px;color:#64748b;line-height:1.6;">
              ⏱ This code expires in <strong>5 minutes</strong>.<br>
              If you did not request this, please ignore this email — your account remains safe.
            </p>
          </td>
        </tr>

        <!-- Footer -->
        <tr>
          <td style="background:#f8fafc;padding:20px 40px;border-top:1px solid #e2e8f0;
                     text-align:center;">
            <p style="margin:0;font-size:12px;color:#94a3b8;line-height:1.6;">
              This is an automated message from <strong>ResHub</strong>.<br>
              Please do not reply to this email.
            </p>
          </td>
        </tr>

      </table>
    </td></tr>
  </table>
</body>
</html>"""

    import smtplib
    from email.mime.multipart import MIMEMultipart
    from email.mime.text import MIMEText

    msg = MIMEMultipart("alternative")
    msg["Subject"] = f"Your ResHub verification code — {otp}"
    msg["From"] = smtp_user
    msg["To"] = email
    msg.attach(MIMEText(html_body, "html"))

    try:
        with smtplib.SMTP("smtp.gmail.com", 587) as server:
            server.ehlo()
            server.starttls()
            server.login(smtp_user, smtp_pass)
            server.sendmail(smtp_user, [email], msg.as_string())
        print(f"✅ OTP sent via Gmail SMTP to {email} ({purpose})")
    except Exception as e:
        print(f"❌ Gmail SMTP error: {e}")
        raise RuntimeError(f"Failed to send OTP email via Gmail: {e}")

# Backward-compat alias — all existing call sites use this name
send_otp_to_console = send_otp_email


class RegisterRequest(BaseModel):
    username: str
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str
    username: str
    user_id: int


@router.post("/register", status_code=201)
def register(body: RegisterRequest, db: Session = Depends(get_db)):
    if db.query(User).filter(User.email == body.email).first():
        raise HTTPException(status_code=400, detail="Email already registered")
    if db.query(User).filter(User.username == body.username).first():
        raise HTTPException(status_code=400, detail="Username taken")

    user = User(
        username=body.username,
        email=body.email,
        hashed_pw=hash_password(body.password),
        unique_id=str(uuid.uuid4()),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return {"message": "User created", "user_id": user.id, "unique_id": user.unique_id}


@router.post("/login", response_model=TokenResponse)
def login(form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == form.username).first()
    if not user or not verify_password(form.password, user.hashed_pw):
        raise HTTPException(status_code=400, detail="Invalid credentials")

    token = create_access_token({"sub": str(user.id)})
    return {
        "access_token": token,
        "token_type": "bearer",
        "username": user.username,
        "user_id": user.id,
    }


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
    invalidate_user_cache(db_user.id)

    profile_pic_path = os.path.join(UPLOAD_DIR, "profiles", f"{db_user.id}.png")
    profile_pic_url = f"/auth/profile-pic/{db_user.id}" if os.path.exists(profile_pic_path) else None

    return ProfileResponse(
        id=db_user.id,
        name=db_user.username,
        email=db_user.email,
        profile_pic_url=profile_pic_url,
    )


# ── Forgot Password ────────────────────────────────────────────────────────
class ForgotPasswordRequest(BaseModel):
    email: str

class ResetPasswordRequest(BaseModel):
    email: str
    otp: str
    new_password: str

@router.post("/forgot-password/send-otp")
def forgot_password_send_otp(body: ForgotPasswordRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == body.email).first()
    if not user:
        raise HTTPException(status_code=404, detail="Email not registered")
    
    with otp_lock:
        data = password_otp_store.get(body.email)
        if data:
            stored_otp, expiry = data
            time_elapsed = time.time() - (expiry - 300)
            if time_elapsed < 20:
                remaining = int(20 - time_elapsed)
                raise HTTPException(status_code=429, detail=f"Please wait {remaining} seconds before requesting another OTP.")
        
        otp = generate_otp()
        password_otp_store[body.email] = (otp, time.time() + 300)
        
    send_otp_to_console(body.email, otp, "Forgot Password")
    return {"message": "OTP sent to email", "otp_simulated": otp}

@router.post("/forgot-password/reset")
def forgot_password_reset(body: ResetPasswordRequest, db: Session = Depends(get_db)):
    with otp_lock:
        data = password_otp_store.get(body.email)
    if not data:
        raise HTTPException(status_code=400, detail="OTP not requested or expired")
    
    stored_otp, expiry = data
    if time.time() > expiry:
        raise HTTPException(status_code=400, detail="OTP expired")
    if stored_otp != body.otp:
        raise HTTPException(status_code=400, detail="Invalid OTP")
        
    user = db.query(User).filter(User.email == body.email).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
        
    user.hashed_pw = hash_password(body.new_password)
    db.commit()
    with otp_lock:
        del password_otp_store[body.email]
    invalidate_user_cache(user.id)
    return {"message": "Password updated successfully"}


# ── Update Email ────────────────────────────────────────────────────────────
class EmailOtpRequest(BaseModel):
    new_email: EmailStr

class VerifyEmailOtpRequest(BaseModel):
    otp: str
    new_email: EmailStr

@router.post("/email-otp/send")
def send_email_otp(body: EmailOtpRequest, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    if db.query(User).filter(User.email == body.new_email).first():
        raise HTTPException(status_code=400, detail="Email already taken")
    
    with otp_lock:
        data = email_otp_store.get(current_user.id)
        if data:
            stored_otp, stored_email, expiry = data
            time_elapsed = time.time() - (expiry - 300)
            if time_elapsed < 20:
                remaining = int(20 - time_elapsed)
                raise HTTPException(status_code=429, detail=f"Please wait {remaining} seconds before requesting another OTP.")
        
        otp = generate_otp()
        email_otp_store[current_user.id] = (otp, body.new_email, time.time() + 300)
        
    send_otp_to_console(body.new_email, otp, "Email Update")
    return {"message": "OTP sent to new email", "otp_simulated": otp}

@router.post("/email-otp/verify")
def verify_email_otp(body: VerifyEmailOtpRequest, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    with otp_lock:
        data = email_otp_store.get(current_user.id)
    if not data:
        raise HTTPException(status_code=400, detail="OTP not requested or expired")
        
    stored_otp, stored_email, expiry = data
    if time.time() > expiry:
        raise HTTPException(status_code=400, detail="OTP expired")
    if stored_otp != body.otp or stored_email != body.new_email:
        raise HTTPException(status_code=400, detail="Invalid OTP or email mismatch")
        
    if db.query(User).filter(User.email == body.new_email).first():
        raise HTTPException(status_code=400, detail="Email already taken by another user")
        
    user = db.query(User).filter(User.id == current_user.id).first()
    user.email = body.new_email
    db.commit()
    db.refresh(user)
    with otp_lock:
        del email_otp_store[current_user.id]
    invalidate_user_cache(user.id)
    return {"message": "Email updated successfully"}


# ── Change Password ─────────────────────────────────────────────────────────
class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str

@router.post("/change-password")
def change_password(body: ChangePasswordRequest, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    user = db.query(User).filter(User.id == current_user.id).first()
    if not verify_password(body.current_password, user.hashed_pw):
        raise HTTPException(status_code=400, detail="Incorrect current password")
    user.hashed_pw = hash_password(body.new_password)
    db.commit()
    return {"message": "Password changed successfully"}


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
    invalidate_user_cache(current_user.id)
    return {"message": "Profile picture removed"}

class DeleteAccountRequest(BaseModel):
    password: str

@router.post("/delete-account")
def delete_account(
    body: DeleteAccountRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    user = db.query(User).filter(User.id == current_user.id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
        
    if not verify_password(body.password, user.hashed_pw):
        raise HTTPException(status_code=400, detail="Incorrect password")
        
    # Delete profile picture if exists
    file_path = os.path.join(UPLOAD_DIR, "profiles", f"{user.id}.png")
    if os.path.exists(file_path):
        try:
            os.remove(file_path)
        except Exception:
            pass
            
    db.delete(user)
    db.commit()
    invalidate_user_cache(user.id)
    return {"message": "Account deleted successfully"}