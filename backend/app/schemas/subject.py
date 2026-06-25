from pydantic import BaseModel
from datetime import datetime


class SubjectCreate(BaseModel):
    name: str
    classroom_id: int


class SubjectUpdate(BaseModel):
    name: str


class SubjectResponse(BaseModel):
    id: int
    name: str
    is_active: bool
    classroom_id: int
    created_at: datetime

    class Config:
        from_attributes = True