from pydantic import BaseModel
from datetime import datetime


class ConceptCreate(BaseModel):
    name: str
    subject_id: int


class ConceptResponse(BaseModel):
    id: int
    name: str
    subject_id: int
    created_at: datetime

    class Config:
        from_attributes = True


