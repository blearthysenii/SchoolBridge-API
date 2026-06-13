from pydantic import BaseModel, EmailStr
from datetime import date


class UserCreate(BaseModel):
    full_name: str
    email: EmailStr
    password: str
    role: str = "teacher"
    date_birth: date | None = None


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


class TokenResponse(BaseModel):
    access_token: str
    token_type: str


class VerifyEmailRequest(BaseModel):
    email: str
    code: str
