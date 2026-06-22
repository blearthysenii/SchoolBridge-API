from pydantic import BaseModel
from datetime import datetime
from typing import Literal


TestStatus = Literal["draft", "published", "archived"]


class TestCreate(BaseModel):
    title: str
    classroom_id: int
    subject_id: int


class TestUpdateStatus(BaseModel):
    status: TestStatus


class TestResponse(BaseModel):
    id: int
    title: str
    status: str
    classroom_id: int
    subject_id: int
    created_at: datetime

    class Config:
        from_attributes = True