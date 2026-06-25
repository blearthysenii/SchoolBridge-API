from pydantic import BaseModel


class DashboardStatsResponse(BaseModel):
    classrooms: int
    students: int
    subjects: int
    concepts: int
    tests: int
    questions: int
    results: int
