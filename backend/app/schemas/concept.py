from pydantic import BaseModel
from datetime import datetime


class ConceptCreate(BaseModel):
    name: str
    subject_id: int


class ConceptUpdate(BaseModel):
    name: str


class ConceptResponse(BaseModel):
    id: int
    name: str
    is_active: bool
    subject_id: int
    created_at: datetime

    class Config:
        from_attributes = True


