from pydantic import BaseModel, field_validator
from datetime import datetime


class ResultCreate(BaseModel):
    student_id: int
    question_id: int
    is_correct: bool


class ResultResponse(BaseModel):
    id: int
    student_id: int
    question_id: int
    is_correct: bool
    created_at: datetime

    class Config:
        from_attributes = True


class BatchAnswerItem(BaseModel):
    question_id: int
    is_correct: bool


class BatchResultCreate(BaseModel):
    student_id: int
    test_id: int
    answers: list[BatchAnswerItem]

    @field_validator("answers")
    @classmethod
    def answers_not_empty(cls, v: list) -> list:
        if not v:
            raise ValueError("answers list cannot be empty")
        return v


class BatchResultResponse(BaseModel):
    submitted: int
    correct: int
    incorrect: int
    score: int
    results: list[ResultResponse]