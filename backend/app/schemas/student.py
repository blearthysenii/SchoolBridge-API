from pydantic import BaseModel
from datetime import date, datetime


class StudentCreate(BaseModel):
    full_name: str
    personal_number: str
    date_birth: date | None = None
    classroom_id: int


class StudentResponse(BaseModel):
    id: int
    full_name: str
    personal_number: str
    date_birth: date | None = None
    classroom_id: int
    created_at: datetime

    class Config:
        from_attributes = True