from pydantic import BaseModel, EmailStr, field_validator
from datetime import date
from typing import Literal


class UserCreate(BaseModel):
    full_name: str
    email: EmailStr
    password: str
    role: Literal["teacher"] = "teacher"
    date_birth: date | None = None

    @field_validator("password")
    @classmethod
    def password_min_length(cls, v: str) -> str:
        if len(v) < 8:
            raise ValueError("Fjalëkalimi duhet të ketë të paktën 8 karaktere")
        return v


class UserResponse(BaseModel):
    id: int
    full_name: str
    email: EmailStr
    role: str
    date_birth: date | None = None

    class Config:
        from_attributes = True


class UserLogin(BaseModel):
    email: EmailStr
    password: str
    remember_me: bool = False


class TokenResponse(BaseModel):
    access_token: str
    token_type: str
    expires_in: int | None = None
    remember_me: bool = False


class VerifyEmailRequest(BaseModel):
    email: str
    code: str


class ResendCodeSchema(BaseModel):
    email: EmailStr


class CheckEmailResponse(BaseModel):
    exists: bool
    is_verified: bool


class RegisterResponse(BaseModel):
    message: str
    email: EmailStr


class GoogleLoginResponse(BaseModel):
    status: str
    access_token: str | None = None
    token_type: str | None = None
    expires_in: int | None = None
    remember_me: bool = False
    email: EmailStr | None = None
    full_name: str | None = None
