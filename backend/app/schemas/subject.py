from pydantic import BaseModel
from datetime import datetime


class SubjectCreate(BaseModel):
    name: str
    classroom_id: int


class SubjectResponse(BaseModel):
    id: int
    name: str
    classroom_id: int
    created_at: datetime

    class Config:
        from_attributes = True