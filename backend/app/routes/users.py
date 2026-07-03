from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from pydantic import BaseModel, EmailStr, field_validator
from datetime import date, datetime, timedelta, timezone
from typing import Literal, Optional
import random

import httpx
from app.database import get_db
from app.models.user import User
from app.schemas.user import (
    UserCreate,
    UserResponse,
    UserLogin,
    TokenResponse,
    CheckEmailResponse,
    RegisterResponse,
    GoogleLoginResponse,
)
from app.utils.security import (
    hash_password,
    verify_password,
    create_access_token,
    get_current_user,
)
from app.utils.email import send_verification_email
from app.core.config import settings
from app.schemas.common import MessageResponse

router = APIRouter(prefix="/users", tags=["Përdoruesit"])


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

    @field_validator("new_password")
    @classmethod
    def password_min_length(cls, v: str) -> str:
        if len(v) < 8:
            raise ValueError("Fjalekalimi i ri duhet te kete te pakten 8 karaktere")
        return v


class GoogleUserInfo(BaseModel):
    email: str
    name: Optional[str] = None
    email_verified: Optional[bool] = True


class GoogleLoginRequest(BaseModel):
    credential: str
    user_info: Optional[GoogleUserInfo] = None
    remember_me: bool = False


class GoogleCompleteRegisterRequest(BaseModel):
    full_name: str
    email: EmailStr
    date_birth: date | None = None
    role: Literal["teacher"] = "teacher"
    password: str
    remember_me: bool = False

    @field_validator("password")
    @classmethod
    def password_min_length(cls, v: str) -> str:
        if len(v) < 8:
            raise ValueError("Fjalekalimi duhet te kete te pakten 8 karaktere")
        return v


def token_expires_delta(remember_me: bool) -> timedelta:
    if remember_me:
        return timedelta(days=settings.REMEMBER_ME_ACCESS_TOKEN_EXPIRE_DAYS)
    return timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)


def token_expires_seconds(remember_me: bool) -> int:
    return int(token_expires_delta(remember_me).total_seconds())


def generate_verification_code() -> str:
    return str(random.randint(100000, 999999))


def get_google_user_from_access_token(access_token: str) -> tuple[str, str | None]:
    try:
        response = httpx.get(
            "https://www.googleapis.com/oauth2/v3/userinfo",
            headers={"Authorization": f"Bearer {access_token}"},
            timeout=10,
        )
    except httpx.RequestError:
        raise HTTPException(
            status_code=400,
            detail="Nuk u verifikua dot llogaria Google. Provoni perseri.",
        )

    if response.status_code >= 400:
        raise HTTPException(status_code=400, detail="Tokeni i Google nuk eshte valid")

    google_user = response.json()
    if not google_user.get("email_verified", False):
        raise HTTPException(
            status_code=400,
            detail="Emaili i llogarise Google nuk eshte i verifikuar",
        )

    email = google_user.get("email")
    if not email:
        raise HTTPException(status_code=400, detail="Emaili i Google nuk u gjet")

    return email, google_user.get("name")


@router.get("/", response_model=MessageResponse)
def get_users():
    return {"message": "Rruga e përdoruesve po funksionon"}


@router.get("/check-email", response_model=CheckEmailResponse)
def check_email(email: EmailStr = Query(...), db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == email).first()

    return {
        "exists": user is not None,
        "is_verified": user.is_verified if user else False,
    }


@router.post("/register", response_model=RegisterResponse)
async def register_user(user_data: UserCreate, db: Session = Depends(get_db)):
    # Janitorial cleanup: there is no background scheduler in this deployment, so
    # stale unverified accounts (verification window expired by more than a day,
    # never retried) are purged opportunistically on each new registration to
    # keep the users table from growing unbounded.
    stale_cutoff = datetime.now(timezone.utc) - timedelta(days=1)
    db.query(User).filter(
        User.is_verified == False,
        User.verification_code_expires_at < stale_cutoff,
    ).delete(synchronize_session=False)
    db.commit()

    existing_user = db.query(User).filter(User.email == user_data.email).first()

    if existing_user and existing_user.is_verified:
        raise HTTPException(status_code=400, detail="Ky email eshte tashmë i regjistruar")

    verification_code = generate_verification_code()
    expires_at = datetime.now(timezone.utc) + timedelta(minutes=15)

    if existing_user and not existing_user.is_verified:
        existing_user.full_name = user_data.full_name
        existing_user.password = hash_password(user_data.password)
        existing_user.role = user_data.role
        existing_user.verification_code = verification_code
        existing_user.verification_code_expires_at = expires_at

        if hasattr(existing_user, "date_birth"):
            existing_user.date_birth = getattr(user_data, "date_birth", None)

        db.commit()
        db.refresh(existing_user)

        await send_verification_email(existing_user.email, verification_code)

        return {
            "message": "Kodi i ri i verifikimit u dergua ne emailin tuaj.",
            "email": existing_user.email,
        }

    new_user = User(
        full_name=user_data.full_name,
        email=user_data.email,
        password=hash_password(user_data.password),
        role=user_data.role,
        is_verified=False,
        verification_code=verification_code,
        verification_code_expires_at=expires_at,
    )

    if hasattr(new_user, "date_birth"):
        new_user.date_birth = getattr(user_data, "date_birth", None)

    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    await send_verification_email(new_user.email, verification_code)

    return {
        "message": "Kodi i verifikimit u dergua ne emailin tuaj.",
        "email": new_user.email,
    }


@router.post("/verify-email", response_model=MessageResponse)
def verify_email(data: VerifyEmailRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == data.email).first()

    if not user:
        raise HTTPException(status_code=404, detail="Perdoruesi nuk u gjet")

    if user.is_verified:
        return {"message": "Emaili eshte tashmë i verifikuar"}

    if user.verification_code != data.code:
        raise HTTPException(status_code=400, detail="Kodi i verifikimit eshte i pasakte")

    if (
        user.verification_code_expires_at
        and user.verification_code_expires_at < datetime.now(timezone.utc)
    ):
        raise HTTPException(
            status_code=400,
            detail="Kodi i verifikimit ka skaduar. Ju lutem kerkoni nje kod te ri.",
        )

    user.is_verified = True
    user.verification_code = None
    user.verification_code_expires_at = None

    db.commit()
    db.refresh(user)

    return {"message": "Emaili u verifikua me sukses"}


@router.post("/resend-code", response_model=MessageResponse)
async def resend_verification_code(
    data: ResendCodeRequest,
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(User.email == data.email).first()

    if not user:
        raise HTTPException(status_code=404, detail="Perdoruesi nuk u gjet.")

    if user.is_verified:
        raise HTTPException(status_code=400, detail="Llogaria eshte tashmë e verifikuar.")

    new_code = generate_verification_code()
    expires_at = datetime.now(timezone.utc) + timedelta(minutes=15)
    user.verification_code = new_code
    user.verification_code_expires_at = expires_at
    db.commit()

    await send_verification_email(user.email, new_code)

    return {"message": "Kodi i ri i verifikimit u dergua."}


@router.post("/forgot-password", response_model=MessageResponse)
async def forgot_password(data: ForgotPasswordRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == data.email).first()

    if not user:
        raise HTTPException(
            status_code=404, detail="Nuk ekziston perdorues me kete email"
        )

    verification_code = generate_verification_code()
    user.verification_code = verification_code
    user.verification_code_expires_at = datetime.now(timezone.utc) + timedelta(minutes=15)

    db.commit()
    db.refresh(user)

    await send_verification_email(user.email, verification_code)

    return {"message": "Kodi per rivendosjen e fjalekalimit u dergua ne emailin tuaj."}


@router.post("/reset-password", response_model=MessageResponse)
def reset_password(data: ResetPasswordRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == data.email).first()

    if not user:
        raise HTTPException(status_code=404, detail="Perdoruesi nuk u gjet")

    if user.verification_code != data.code:
        raise HTTPException(status_code=400, detail="Kodi i rivendosjes eshte i pasakte")

    if (
        user.verification_code_expires_at
        and user.verification_code_expires_at < datetime.now(timezone.utc)
    ):
        raise HTTPException(
            status_code=400,
            detail="Kodi i rivendosjes ka skaduar. Ju lutem kerkoni nje kod te ri.",
        )

    user.password = hash_password(data.new_password)
    user.verification_code = None
    user.verification_code_expires_at = None
    user.is_verified = True

    db.commit()
    db.refresh(user)

    return {"message": "Fjalekalimi u rivendos me sukses."}


@router.post("/login", response_model=TokenResponse)
def login_user(user_data: UserLogin, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == user_data.email).first()

    if not user:
        raise HTTPException(status_code=401, detail="Email ose fjalekalim i pasakte")

    if not verify_password(user_data.password, user.password):
        raise HTTPException(status_code=401, detail="Email ose fjalekalim i pasakte")

    if not user.is_verified:
        raise HTTPException(
            status_code=403, detail="Ju lutem verifikoni emailin tuaj para se te hyni"
        )

    token = create_access_token(
        {
            "user_id": user.id,
            "email": user.email,
            "role": user.role,
        },
        expires_delta=token_expires_delta(user_data.remember_me),
    )

    return {
        "access_token": token,
        "token_type": "bearer",
        "expires_in": token_expires_seconds(user_data.remember_me),
        "remember_me": user_data.remember_me,
    }


@router.post("/google-login", response_model=GoogleLoginResponse)
def google_login(data: GoogleLoginRequest, db: Session = Depends(get_db)):
    try:
        # Rruga e re: useGoogleLogin dergon access_token. Backend e verifikon
        # direkt te Google dhe nuk i beson email-it te derguar nga klienti.
        if data.user_info:
            email, full_name = get_google_user_from_access_token(data.credential)

        # Rruga e vjeter: GoogleLogin komponenti dergon id_token si credential
        else:
            from google.oauth2 import id_token
            from google.auth.transport import requests

            google_user = id_token.verify_oauth2_token(
                data.credential,
                requests.Request(),
                settings.GOOGLE_CLIENT_ID,
                clock_skew_in_seconds=10,
            )

            if not google_user.get("email_verified"):
                raise HTTPException(
                    status_code=400,
                    detail="Emaili i llogarise Google nuk eshte i verifikuar",
                )

            email = google_user.get("email")
            full_name = google_user.get("name")

            if not email:
                raise HTTPException(status_code=400, detail="Emaili i Google nuk u gjet")

        user = db.query(User).filter(User.email == email).first()

        if user:
            token = create_access_token(
                {
                    "user_id": user.id,
                    "email": user.email,
                    "role": user.role,
                },
                expires_delta=token_expires_delta(data.remember_me),
            )

            return {
                "status": "existing_user",
                "access_token": token,
                "token_type": "bearer",
                "expires_in": token_expires_seconds(data.remember_me),
                "remember_me": data.remember_me,
            }

        return {
            "status": "new_user",
            "email": email,
            "full_name": full_name,
        }

    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=400, detail="Hyrja me Google deshtoi. Provo perseri.")


@router.post("/google-complete-register", response_model=TokenResponse)
def google_complete_register(
    data: GoogleCompleteRegisterRequest, db: Session = Depends(get_db)
):
    existing_user = db.query(User).filter(User.email == data.email).first()

    if existing_user:
        raise HTTPException(status_code=400, detail="Perdoruesi ekziston tashmë")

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
        },
        expires_delta=token_expires_delta(data.remember_me),
    )

    return {
        "access_token": token,
        "token_type": "bearer",
        "expires_in": token_expires_seconds(data.remember_me),
        "remember_me": data.remember_me,
    }


@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user)):
    return current_user
