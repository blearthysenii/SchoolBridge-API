from pydantic import BaseModel
from datetime import datetime


class TestCreate(BaseModel):
    title: str
    classroom_id: int
    subject_id: int


class TestResponse(BaseModel):
    id: int
    title: str
    classroom_id: int
    subject_id: int
    created_at: datetime

    class Config:
        from_attributes = True