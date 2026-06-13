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
from app.utils.security import get_current_user

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("/stats")
def get_dashboard_stats(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    classrooms = db.query(Classroom).filter(
        Classroom.teacher_id == current_user.id
    ).all()

    classroom_ids = [classroom.id for classroom in classrooms]

    if not classroom_ids:
        return {
            "classrooms": 0,
            "students": 0,
            "subjects": 0,
            "concepts": 0,
            "tests": 0,
            "questions": 0,
            "results": 0,
        }

    students_count = db.query(Student).filter(
        Student.classroom_id.in_(classroom_ids)
    ).count()

    subjects_count = db.query(Subject).filter(
        Subject.classroom_id.in_(classroom_ids)
    ).count()

    subject_ids = [
        subject.id
        for subject in db.query(Subject).filter(
            Subject.classroom_id.in_(classroom_ids)
        ).all()
    ]

    concepts_count = 0
    if subject_ids:
        concepts_count = db.query(Concept).filter(
            Concept.subject_id.in_(subject_ids)
        ).count()

    tests_count = db.query(Test).filter(
        Test.classroom_id.in_(classroom_ids)
    ).count()

    test_ids = [
        test.id
        for test in db.query(Test).filter(
            Test.classroom_id.in_(classroom_ids)
        ).all()
    ]

    questions_count = 0
    if test_ids:
        questions_count = db.query(Question).filter(
            Question.test_id.in_(test_ids)
        ).count()

    student_ids = [
        student.id
        for student in db.query(Student).filter(
            Student.classroom_id.in_(classroom_ids)
        ).all()
    ]

    results_count = 0
    if student_ids:
        results_count = db.query(Result).filter(
            Result.student_id.in_(student_ids)
        ).count()

    return {
        "classrooms": len(classrooms),
        "students": students_count,
        "subjects": subjects_count,
        "concepts": concepts_count,
        "tests": tests_count,
        "questions": questions_count,
        "results": results_count,
    }