from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from pydantic import BaseModel, EmailStr
from datetime import date
import random

from google.oauth2 import id_token
from google.auth.transport import requests

from app.database import get_db
from app.models.user import User
from app.schemas.user import UserCreate, UserResponse, UserLogin, TokenResponse
from app.utils.security import (
    hash_password,
    verify_password,
    create_access_token,
    get_current_user,
)
from app.utils.email import send_verification_email
from app.core.config import settings

router = APIRouter(prefix="/users", tags=["Users"])


class VerifyEmailRequest(BaseModel):
    email: EmailStr
    code: str


class ResendCodeRequest(BaseModel):
    email: EmailStr


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    email: EmailStr
    code: str
    new_password: str


class GoogleLoginRequest(BaseModel):
    credential: str


class GoogleCompleteRegisterRequest(BaseModel):
    full_name: str
    email: EmailStr
    date_birth: date | None = None
    role: str
    password: str


def generate_verification_code():
    return str(random.randint(100000, 999999))


@router.get("/")
def get_users():
    return {"message": "Users route is working"}


@router.get("/check-email")
def check_email(email: EmailStr = Query(...), db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == email).first()

    return {
        "exists": user is not None,
        "is_verified": user.is_verified if user else False,
    }


@router.post("/register")
async def register_user(user_data: UserCreate, db: Session = Depends(get_db)):
    existing_user = db.query(User).filter(User.email == user_data.email).first()

    if existing_user and existing_user.is_verified:
        raise HTTPException(status_code=400, detail="Email already registered")

    verification_code = generate_verification_code()

    if existing_user and not existing_user.is_verified:
        existing_user.full_name = user_data.full_name
        existing_user.password = hash_password(user_data.password)
        existing_user.role = user_data.role
        existing_user.verification_code = verification_code

        if hasattr(existing_user, "date_birth"):
            existing_user.date_birth = getattr(user_data, "date_birth", None)

        db.commit()
        db.refresh(existing_user)

        await send_verification_email(existing_user.email, verification_code)

        return {
            "message": "New verification code sent to your Gmail.",
            "email": existing_user.email,
        }

    new_user = User(
        full_name=user_data.full_name,
        email=user_data.email,
        password=hash_password(user_data.password),
        role=user_data.role,
        is_verified=False,
        verification_code=verification_code,
    )

    if hasattr(new_user, "date_birth"):
        new_user.date_birth = getattr(user_data, "date_birth", None)

    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    await send_verification_email(new_user.email, verification_code)

    return {
        "message": "Verification code sent to your Gmail.",
        "email": new_user.email,
    }


@router.post("/verify-email")
def verify_email(data: VerifyEmailRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == data.email).first()

    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    if user.is_verified:
        return {"message": "Email is already verified"}

    if user.verification_code != data.code:
        raise HTTPException(status_code=400, detail="Invalid verification code")

    user.is_verified = True
    user.verification_code = None

    db.commit()
    db.refresh(user)

    return {"message": "Email verified successfully"}


@router.post("/resend-code")
async def resend_code(data: ResendCodeRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == data.email).first()

    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    if user.is_verified:
        raise HTTPException(status_code=400, detail="Email is already verified")

    verification_code = generate_verification_code()
    user.verification_code = verification_code

    db.commit()
    db.refresh(user)

    await send_verification_email(user.email, verification_code)

    return {"message": "Verification code resent to your Gmail"}


@router.post("/forgot-password")
async def forgot_password(data: ForgotPasswordRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == data.email).first()

    if not user:
        raise HTTPException(
            status_code=404, detail="User with this email does not exist"
        )

    verification_code = generate_verification_code()
    user.verification_code = verification_code

    db.commit()
    db.refresh(user)

    await send_verification_email(user.email, verification_code)

    return {"message": "Password reset code sent to your email."}


@router.post("/reset-password")
def reset_password(data: ResetPasswordRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == data.email).first()

    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    if user.verification_code != data.code:
        raise HTTPException(status_code=400, detail="Invalid reset code")

    user.password = hash_password(data.new_password)
    user.verification_code = None
    user.is_verified = True

    db.commit()
    db.refresh(user)

    return {"message": "Password reset successfully."}


@router.post("/login", response_model=TokenResponse)
def login_user(user_data: UserLogin, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == user_data.email).first()

    if not user:
        raise HTTPException(status_code=401, detail="Invalid email or password")

    if not verify_password(user_data.password, user.password):
        raise HTTPException(status_code=401, detail="Invalid email or password")

    if not user.is_verified:
        raise HTTPException(
            status_code=403, detail="Please verify your Gmail before logging in"
        )

    token = create_access_token(
        {
            "user_id": user.id,
            "email": user.email,
            "role": user.role,
        }
    )

    return {
        "access_token": token,
        "token_type": "bearer",
    }


@router.post("/google-login")
def google_login(data: GoogleLoginRequest, db: Session = Depends(get_db)):
    try:
        google_user = id_token.verify_oauth2_token(
            data.credential,
            requests.Request(),
            settings.GOOGLE_CLIENT_ID,
            clock_skew_in_seconds=10,
        )
        email = google_user.get("email")
        full_name = google_user.get("name")

        if not email:
            raise HTTPException(status_code=400, detail="Google email not found")

        user = db.query(User).filter(User.email == email).first()

        if user:
            token = create_access_token(
                {
                    "user_id": user.id,
                    "email": user.email,
                    "role": user.role,
                }
            )

            return {
                "status": "existing_user",
                "access_token": token,
                "token_type": "bearer",
            }

        return {
            "status": "new_user",
            "email": email,
            "full_name": full_name,
        }

    except HTTPException:
        raise
    except Exception as e:
        print("GOOGLE TOKEN ERROR:", e)
        raise HTTPException(status_code=400, detail="Invalid Google token")


@router.post("/google-complete-register")
def google_complete_register(
    data: GoogleCompleteRegisterRequest, db: Session = Depends(get_db)
):
    existing_user = db.query(User).filter(User.email == data.email).first()

    if existing_user:
        raise HTTPException(status_code=400, detail="User already exists")

    new_user = User(
        full_name=data.full_name,
        email=data.email,
        password=hash_password(data.password),
        role=data.role,
        is_verified=True,
        verification_code=None,
    )

    if hasattr(new_user, "date_birth"):
        new_user.date_birth = data.date_birth

    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    token = create_access_token(
        {
            "user_id": new_user.id,
            "email": new_user.email,
            "role": new_user.role,
        }
    )

    return {
        "access_token": token,
        "token_type": "bearer",
    }


@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user)):
    return current_user
