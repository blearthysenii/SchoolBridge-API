from pydantic import BaseModel


class ConceptStat(BaseModel):
    concept_id: int
    concept_name: str
    subject_id: int
    subject_name: str
    correct: int
    incorrect: int
    total: int
    success_rate: int
    is_gap: bool


class StudentAnalyticsResponse(BaseModel):
    student_id: int
    student_name: str
    parent_phone: str | None = None
    final_grade: int | None = None
    total_results: int
    correct: int
    incorrect: int
    success_rate: int
    concepts: list[ConceptStat]
    learning_gaps: list[ConceptStat]


class ClassroomAnalyticsResponse(BaseModel):
    classroom_id: int
    classroom_name: str
    grade: int
    total_students: int
    total_results: int
    correct: int
    incorrect: int
    success_rate: int
    concepts: list[ConceptStat]
    learning_gaps: list[ConceptStat]


class TestConceptStat(BaseModel):
    concept_id: int
    concept_name: str
    correct: int
    total: int
    success_rate: int
    is_gap: bool


class QuestionStat(BaseModel):
    question_id: int
    question_text: str
    concept_id: int
    concept_name: str
    correct: int
    total: int
    success_rate: int
    question_number: int


class StudentRanking(BaseModel):
    student_id: int
    student_name: str
    correct: int
    total: int
    score: int
    rank: int


class TestAnalyticsResponse(BaseModel):
    test_id: int
    test_title: str
    subject_name: str
    classroom_name: str
    total_students: int
    students_completed: int
    average_score: int
    student_ranking: list[StudentRanking]
    question_stats: list[QuestionStat]
    concept_stats: list[TestConceptStat]
    weakest_concepts: list[TestConceptStat]
    strongest_concepts: list[TestConceptStat]
