from datetime import datetime

from pydantic import BaseModel, field_validator


class TestSessionCreate(BaseModel):
    test_id: int


class TestSessionResponse(BaseModel):
    id: int
    test_id: int
    classroom_id: int
    teacher_id: int
    session_code: str
    status: str
    started_at: datetime | None = None
    paused_at: datetime | None = None
    resumed_at: datetime | None = None
    ended_at: datetime | None = None
    created_at: datetime

    class Config:
        from_attributes = True


class StudentAttemptSummary(BaseModel):
    attempt_id: int
    student_id: int
    student_name: str
    student_code: str
    status: str
    score: int | None = None
    max_score: int | None = None
    percentage: float | None = None
    started_at: datetime | None = None
    submitted_at: datetime | None = None
    created_at: datetime


class TestSessionDetailResponse(TestSessionResponse):
    test_title: str
    classroom_name: str
    attempts: list[StudentAttemptSummary]


class PublicJoinRequest(BaseModel):
    session_code: str
    student_code: str

    @field_validator("session_code", "student_code")
    @classmethod
    def strip_codes(cls, value: str) -> str:
        return value.strip()


class PublicQuestionOption(BaseModel):
    id: int
    option_text: str


class PublicQuestion(BaseModel):
    id: int
    question_text: str
    question_type: str
    points: int
    options: list[PublicQuestionOption]


class PublicSavedAnswer(BaseModel):
    question_id: int
    selected_option_id: int | None = None
    written_answer: str | None = None


class PublicAttemptResponse(BaseModel):
    attempt_id: int
    session_id: int
    session_code: str
    session_status: str
    attempt_status: str
    test_id: int
    test_title: str
    questions: list[PublicQuestion]
    saved_answers: list[PublicSavedAnswer] = []


class PublicAnswerSubmit(BaseModel):
    question_id: int
    selected_option_id: int | None = None
    written_answer: str | None = None


class PublicSubmitRequest(BaseModel):
    answers: list[PublicAnswerSubmit]


class PublicSubmitResponse(BaseModel):
    message: str


class TeacherAnswerResult(BaseModel):
    answer_id: int
    question_id: int
    question_text: str
    concept_id: int
    concept_name: str
    expected_answer: str | None = None
    selected_option_id: int | None = None
    selected_option_text: str | None = None
    written_answer: str | None = None
    is_correct: bool | None = None
    ai_points_earned: int
    points_earned: int
    max_points: int
    ai_feedback_for_teacher: str | None = None
    ai_confidence: float | None = None
    needs_teacher_review: bool = False
    teacher_points_override: int | None = None
    teacher_feedback_override: str | None = None
    feedback_for_teacher: str | None = None
    graded_by: str


class TeacherAnswerOverrideRequest(BaseModel):
    points_earned: int
    feedback: str | None = None
    is_correct: bool | None = None


class TeacherAttemptResult(StudentAttemptSummary):
    answers: list[TeacherAnswerResult]


class TestSessionResultsResponse(TestSessionResponse):
    test_title: str
    classroom_name: str
    results: list[TeacherAttemptResult]


class SessionStudentConceptStat(BaseModel):
    concept_id: int
    concept_name: str
    correct: int
    total: int
    points_earned: int
    max_points: int
    success_rate: int
    is_gap: bool


class SessionStudentAnalytics(BaseModel):
    student_id: int
    student_name: str
    student_code: str
    score: int | None = None
    max_score: int | None = None
    percentage: float | None = None
    status: str
    concepts: list[SessionStudentConceptStat]
    learning_gaps: list[SessionStudentConceptStat]


class SessionClassroomConceptStat(SessionStudentConceptStat):
    students_struggled: int
    students_total: int
    struggled_percentage: int


class TestSessionAnalyticsResponse(BaseModel):
    session_id: int
    session_code: str
    status: str
    test_id: int
    test_title: str
    classroom_id: int
    classroom_name: str
    total_students: int
    joined_count: int
    submitted_count: int
    average_score: float
    student_results: list[StudentAttemptSummary]
    student_concept_stats: list[SessionStudentAnalytics]
    concept_stats: list[SessionClassroomConceptStat]
    classroom_gaps: list[SessionClassroomConceptStat]
