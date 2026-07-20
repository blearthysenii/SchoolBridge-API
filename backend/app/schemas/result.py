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
    points_earned: int | None = None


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


class TestQuestionResultResponse(BaseModel):
    question_id: int
    question_text: str
    question_type: str
    student_answer: str | None = None
    expected_answer: str | None = None
    current_is_correct: bool | None = None
    current_points: int | None = None
    ai_points_earned: int | None = None
    max_points: int
    graded_by: str | None = None
    ai_feedback_for_teacher: str | None = None
    ai_confidence: float | None = None
    teacher_points_override: int | None = None
    teacher_feedback_override: str | None = None
    needs_teacher_review: bool = False
    source_type: str | None = None
    answer_id: int | None = None
    result_id: int | None = None


class TestResultStateResponse(BaseModel):
    student_id: int
    test_id: int
    has_existing_results: bool
    submitted: int
    correct: int
    incorrect: int
    score: int
    questions: list[TestQuestionResultResponse]


class TestResultUpdateRequest(BaseModel):
    answers: list[BatchAnswerItem]

    @field_validator("answers")
    @classmethod
    def answers_not_empty(cls, v: list) -> list:
        if not v:
            raise ValueError("Lista e pÃ«rgjigjeve nuk mund tÃ« jetÃ« bosh")
        return v
