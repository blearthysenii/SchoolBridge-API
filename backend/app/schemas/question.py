from pydantic import BaseModel
from datetime import datetime


class QuestionCreate(BaseModel):
    question_text: str
    test_id: int
    concept_id: int


class QuestionResponse(BaseModel):
    id: int
    question_text: str
    test_id: int
    concept_id: int
    created_at: datetime

    class Config:
        from_attributes = True