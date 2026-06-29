from datetime import datetime

from pydantic import BaseModel


class DashboardStatsResponse(BaseModel):
    classrooms: int
    students: int
    subjects: int
    concepts: int
    tests: int
    questions: int
    results: int


class DashboardWeakestClassroom(BaseModel):
    classroom_id: int
    classroom_name: str
    accuracy: float
    total_answers: int


class DashboardGapSummary(BaseModel):
    concepts_need_attention: int
    students_below_60: int
    weakest_classroom: DashboardWeakestClassroom | None = None


class DashboardWeakConcept(BaseModel):
    concept_id: int
    concept_name: str
    subject_name: str
    classroom_name: str
    accuracy: float
    total_answers: int


class DashboardLowStudent(BaseModel):
    student_id: int
    student_name: str
    classroom_name: str
    accuracy: float
    total_answers: int


class DashboardRecentTest(BaseModel):
    test_id: int
    title: str
    subject_name: str
    classroom_name: str
    status: str
    created_at: datetime


class DashboardRecentActivity(BaseModel):
    type: str
    label: str
    detail: str | None = None
    created_at: datetime
    href: str | None = None


class DashboardInsightsResponse(BaseModel):
    summary: DashboardGapSummary
    weak_concepts: list[DashboardWeakConcept]
    students_need_attention: list[DashboardLowStudent]
    recent_tests: list[DashboardRecentTest]
    recent_activity: list[DashboardRecentActivity]
