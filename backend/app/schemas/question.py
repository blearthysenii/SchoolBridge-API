from pydantic import BaseModel, Field
from datetime import datetime
from typing import Literal


QuestionType = Literal[
    "multiple_choice",
    "short_answer",
    "true_false",
    "essay"
]

LayoutPosition = Literal[
    "full",
    "left",
    "right"
]


class QuestionOptionCreate(BaseModel):
    option_text: str
    is_correct: bool = False


class QuestionOptionResponse(BaseModel):
    id: int
    question_id: int
    option_text: str
    is_correct: bool

    class Config:
        from_attributes = True


class QuestionCreate(BaseModel):
    question_text: str
    test_id: int
    concept_id: int
    question_type: QuestionType = "multiple_choice"
    layout_position: LayoutPosition = "full"
    points: int = 1
    expected_answer: str | None = None
    options: list[QuestionOptionCreate] = Field(default_factory=list)


class QuestionResponse(BaseModel):
    id: int
    question_text: str
    test_id: int
    concept_id: int
    question_type: str
    layout_position: str
    points: int
    expected_answer: str | None = None
    created_at: datetime
    options: list[QuestionOptionResponse] = []

    class Config:
        from_attributes = True


class QuestionWithContextResponse(BaseModel):
    id: int
    question_text: str
    test_id: int
    concept_id: int
    concept_name: str
    subject_id: int
    subject_name: str
    question_type: str
    layout_position: str
    points: int
    expected_answer: str | None = None
