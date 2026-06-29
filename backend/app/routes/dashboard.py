from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User
from app.models.classroom import Classroom
from app.models.student import Student
from app.models.subject import Subject
from app.models.concept import Concept
from app.models.test import Test
from app.models.question import Question
from app.models.result import Result
from app.utils.security import require_teacher
from app.schemas.dashboard import DashboardStatsResponse

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("/stats", response_model=DashboardStatsResponse)
def get_dashboard_stats(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher),
):
    classroom_ids_subquery = db.query(Classroom.id).filter(
        Classroom.teacher_id == current_user.id,
        Classroom.is_active == True,
    ).subquery()

    classrooms_count = db.query(Classroom).filter(
        Classroom.teacher_id == current_user.id,
        Classroom.is_active == True,
    ).count()

    if classrooms_count == 0:
        return {
            "classrooms": 0,
            "students": 0,
            "subjects": 0,
            "concepts": 0,
            "tests": 0,
            "questions": 0,
            "results": 0,
        }

    subject_ids_subquery = db.query(Subject.id).filter(
        Subject.classroom_id.in_(classroom_ids_subquery)
    ).subquery()

    test_ids_subquery = db.query(Test.id).filter(
        Test.classroom_id.in_(classroom_ids_subquery)
    ).subquery()

    student_ids_subquery = db.query(Student.id).filter(
        Student.classroom_id.in_(classroom_ids_subquery)
    ).subquery()

    students_count = db.query(Student).filter(
        Student.classroom_id.in_(classroom_ids_subquery)
    ).count()

    subjects_count = db.query(Subject).filter(
        Subject.classroom_id.in_(classroom_ids_subquery)
    ).count()

    concepts_count = db.query(Concept).filter(
        Concept.subject_id.in_(subject_ids_subquery)
    ).count()

    tests_count = db.query(Test).filter(
        Test.classroom_id.in_(classroom_ids_subquery)
    ).count()

    questions_count = db.query(Question).filter(
        Question.test_id.in_(test_ids_subquery)
    ).count()

    results_count = db.query(Result).filter(
        Result.student_id.in_(student_ids_subquery)
    ).count()

    return {
        "classrooms": classrooms_count,
        "students": students_count,
        "subjects": subjects_count,
        "concepts": concepts_count,
        "tests": tests_count,
        "questions": questions_count,
        "results": results_count,
    }