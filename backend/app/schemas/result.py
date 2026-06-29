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


class ResultWithContextResponse(BaseModel):
    id: int
    student_id: int
    question_id: int
    question_text: str
    concept_id: int
    concept_name: str
    subject_id: int
    subject_name: str
    is_correct: bool
    created_at: datetime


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
            raise ValueError("Lista e përgjigjeve nuk mund të jetë bosh")
        return v


class BatchResultResponse(BaseModel):
    submitted: int
    correct: int
    incorrect: int
    score: int
    results: list[ResultResponse]
