from pydantic import BaseModel
from datetime import datetime


class ClassroomCreate(BaseModel):
    name: str
    grade: int
    description: str | None = None


class ClassroomResponse(BaseModel):
    id: int
    name: str
    grade: int
    description: str | None = None
    teacher_id: int
    created_at: datetime

    class Config:
        from_attributes = True