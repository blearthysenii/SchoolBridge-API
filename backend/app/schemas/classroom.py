from pydantic import BaseModel
from datetime import datetime


class ClassroomCreate(BaseModel):
    name: str
    grade: int
    start_month: str
    start_year: int
    end_month: str
    end_year: int
    description: str | None = None


class ClassroomUpdate(BaseModel):
    name: str | None = None
    grade: int | None = None
    start_month: str | None = None
    start_year: int | None = None
    end_month: str | None = None
    end_year: int | None = None
    description: str | None = None


class ClassroomResponse(BaseModel):
    id: int
    name: str
    grade: int
    description: str | None = None
    start_month: str | None = None
    start_year: int | None = None
    end_month: str | None = None
    end_year: int | None = None
    is_active: bool
    teacher_id: int
    created_at: datetime
    deactivated_at: datetime | None = None

    class Config:
        from_attributes = True
