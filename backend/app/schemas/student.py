from pydantic import BaseModel
from datetime import date, datetime


class StudentCreate(BaseModel):
    full_name: str
    personal_number: str
    parent_phone: str | None = None
    final_grade: int | None = None
    date_birth: date | None = None
    classroom_id: int


class StudentUpdate(BaseModel):
    full_name: str | None = None
    personal_number: str | None = None
    parent_phone: str | None = None
    final_grade: int | None = None
    date_birth: date | None = None


class StudentResponse(BaseModel):
    id: int
    full_name: str
    student_code: str
    personal_number: str
    parent_phone: str | None = None
    final_grade: int | None = None
    date_birth: date | None = None
    is_active: bool
    classroom_id: int
    created_at: datetime

    class Config:
        from_attributes = True
