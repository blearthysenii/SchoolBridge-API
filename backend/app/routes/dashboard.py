from fastapi import APIRouter, Depends
from sqlalchemy import case, func, select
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
from app.schemas.dashboard import DashboardInsightsResponse, DashboardStatsResponse

router = APIRouter(prefix="/dashboard", tags=["Paneli kryesor"])


def percentage(correct: int | None, total: int | None) -> float:
    if not total:
        return 0.0
    return round(((correct or 0) / total) * 100, 1)


@router.get("/stats", response_model=DashboardStatsResponse)
def get_dashboard_stats(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher),
):
    classroom_ids_query = select(Classroom.id).where(
        Classroom.teacher_id == current_user.id,
        Classroom.is_active == True,
    )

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

    subject_ids_query = select(Subject.id).where(
        Subject.classroom_id.in_(classroom_ids_query)
    )

    test_ids_query = select(Test.id).where(
        Test.classroom_id.in_(classroom_ids_query)
    )

    student_ids_query = select(Student.id).where(
        Student.classroom_id.in_(classroom_ids_query)
    )

    students_count = db.query(Student).filter(
        Student.classroom_id.in_(classroom_ids_query),
        Student.is_active == True,
    ).count()

    subjects_count = db.query(Subject).filter(
        Subject.classroom_id.in_(classroom_ids_query),
        Subject.is_active == True,
    ).count()

    concepts_count = db.query(Concept).filter(
        Concept.subject_id.in_(subject_ids_query),
        Concept.is_active == True,
    ).count()

    tests_count = db.query(Test).filter(
        Test.classroom_id.in_(classroom_ids_query),
        Test.status != "archived",
    ).count()

    questions_count = db.query(Question).filter(
        Question.test_id.in_(test_ids_query)
    ).count()

    results_count = db.query(Result).filter(
        Result.student_id.in_(student_ids_query)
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


@router.get("/insights", response_model=DashboardInsightsResponse)
def get_dashboard_insights(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher),
):
    correct_answers = func.sum(case((Result.is_correct == True, 1), else_=0))

    concept_rows = (
        db.query(
            Concept.id.label("concept_id"),
            Concept.name.label("concept_name"),
            Subject.name.label("subject_name"),
            Classroom.name.label("classroom_name"),
            func.count(Result.id).label("total_answers"),
            correct_answers.label("correct_answers"),
        )
        .join(Subject, Concept.subject_id == Subject.id)
        .join(Classroom, Subject.classroom_id == Classroom.id)
        .join(Question, Question.concept_id == Concept.id)
        .join(Test, Question.test_id == Test.id)
        .join(Result, Result.question_id == Question.id)
        .join(Student, Result.student_id == Student.id)
        .filter(
            Classroom.teacher_id == current_user.id,
            Classroom.is_active == True,
            Subject.is_active == True,
            Concept.is_active == True,
            Student.is_active == True,
            Student.classroom_id == Classroom.id,
            Test.classroom_id == Classroom.id,
            Test.subject_id == Subject.id,
            Test.status != "archived",
        )
        .group_by(Concept.id, Concept.name, Subject.name, Classroom.name)
        .all()
    )

    weak_concepts = [
        {
            "concept_id": row.concept_id,
            "concept_name": row.concept_name,
            "subject_name": row.subject_name,
            "classroom_name": row.classroom_name,
            "accuracy": percentage(row.correct_answers, row.total_answers),
            "total_answers": row.total_answers,
        }
        for row in concept_rows
    ]
    weak_concepts.sort(key=lambda item: (item["accuracy"], -item["total_answers"]))

    student_rows = (
        db.query(
            Student.id.label("student_id"),
            Student.full_name.label("student_name"),
            Classroom.name.label("classroom_name"),
            func.count(Result.id).label("total_answers"),
            correct_answers.label("correct_answers"),
        )
        .join(Classroom, Student.classroom_id == Classroom.id)
        .join(Result, Result.student_id == Student.id)
        .join(Question, Result.question_id == Question.id)
        .join(Test, Question.test_id == Test.id)
        .join(Concept, Question.concept_id == Concept.id)
        .join(Subject, Concept.subject_id == Subject.id)
        .filter(
            Classroom.teacher_id == current_user.id,
            Classroom.is_active == True,
            Student.is_active == True,
            Subject.is_active == True,
            Concept.is_active == True,
            Test.classroom_id == Classroom.id,
            Test.subject_id == Subject.id,
            Test.status != "archived",
        )
        .group_by(Student.id, Student.full_name, Classroom.name)
        .all()
    )

    low_students = [
        {
            "student_id": row.student_id,
            "student_name": row.student_name,
            "classroom_name": row.classroom_name,
            "accuracy": percentage(row.correct_answers, row.total_answers),
            "total_answers": row.total_answers,
        }
        for row in student_rows
    ]
    low_students.sort(key=lambda item: (item["accuracy"], -item["total_answers"]))

    classroom_rows = (
        db.query(
            Classroom.id.label("classroom_id"),
            Classroom.name.label("classroom_name"),
            func.count(Result.id).label("total_answers"),
            correct_answers.label("correct_answers"),
        )
        .join(Student, Student.classroom_id == Classroom.id)
        .join(Result, Result.student_id == Student.id)
        .join(Question, Result.question_id == Question.id)
        .join(Test, Question.test_id == Test.id)
        .join(Concept, Question.concept_id == Concept.id)
        .join(Subject, Concept.subject_id == Subject.id)
        .filter(
            Classroom.teacher_id == current_user.id,
            Classroom.is_active == True,
            Student.is_active == True,
            Subject.is_active == True,
            Concept.is_active == True,
            Test.classroom_id == Classroom.id,
            Test.subject_id == Subject.id,
            Test.status != "archived",
        )
        .group_by(Classroom.id, Classroom.name)
        .all()
    )

    classroom_performance = [
        {
            "classroom_id": row.classroom_id,
            "classroom_name": row.classroom_name,
            "accuracy": percentage(row.correct_answers, row.total_answers),
            "total_answers": row.total_answers,
        }
        for row in classroom_rows
    ]
    classroom_performance.sort(key=lambda item: (item["accuracy"], -item["total_answers"]))
    weakest_classroom = classroom_performance[0] if classroom_performance else None

    recent_test_rows = (
        db.query(Test, Subject.name.label("subject_name"), Classroom.name.label("classroom_name"))
        .join(Classroom, Test.classroom_id == Classroom.id)
        .join(Subject, Test.subject_id == Subject.id)
        .filter(
            Classroom.teacher_id == current_user.id,
            Classroom.is_active == True,
            Subject.is_active == True,
            Test.status != "archived",
        )
        .order_by(Test.created_at.desc())
        .limit(5)
        .all()
    )
    recent_tests = [
        {
            "test_id": test.id,
            "title": test.title,
            "subject_name": subject_name,
            "classroom_name": classroom_name,
            "status": test.status,
            "created_at": test.created_at,
        }
        for test, subject_name, classroom_name in recent_test_rows
    ]

    activity = []

    for classroom in (
        db.query(Classroom)
        .filter(Classroom.teacher_id == current_user.id)
        .order_by(Classroom.created_at.desc())
        .limit(6)
        .all()
    ):
        activity.append(
            {
                "type": "class_created",
                "label": f'Klasa "{classroom.name}" u krijua',
                "detail": f"Viti {classroom.grade}",
                "created_at": classroom.created_at,
                "href": f"/classrooms/{classroom.id}" if classroom.is_active else "/inactive-classrooms",
            }
        )

    for test, subject_name, classroom_name in recent_test_rows:
        activity.append(
            {
                "type": "test_created",
                "label": f'Testi "{test.title}" u krijua',
                "detail": f"{subject_name} · {classroom_name}",
                "created_at": test.created_at,
                "href": f"/tests/{test.id}",
            }
        )

    submission_rows = (
        db.query(
            Student.id.label("student_id"),
            Student.full_name.label("student_name"),
            Test.id.label("test_id"),
            Test.title.label("test_title"),
            Classroom.name.label("classroom_name"),
            func.max(Result.created_at).label("created_at"),
            func.count(Result.id).label("answers"),
        )
        .select_from(Result)
        .join(Question, Result.question_id == Question.id)
        .join(Test, Question.test_id == Test.id)
        .join(Student, Result.student_id == Student.id)
        .join(Classroom, Student.classroom_id == Classroom.id)
        .filter(
            Classroom.teacher_id == current_user.id,
            Classroom.is_active == True,
            Student.is_active == True,
            Student.classroom_id == Test.classroom_id,
            Test.status != "archived",
        )
        .group_by(Student.id, Student.full_name, Test.id, Test.title, Classroom.name)
        .order_by(func.max(Result.created_at).desc())
        .limit(6)
        .all()
    )
    for row in submission_rows:
        activity.append(
            {
                "type": "results_submitted",
                "label": f"Rezultatet u dorëzuan për {row.student_name}",
                "detail": f'{row.test_title} · {row.answers} përgjigje',
                "created_at": row.created_at,
                "href": f"/students/{row.student_id}/results",
            }
        )

    for classroom in (
        db.query(Classroom)
        .filter(
            Classroom.teacher_id == current_user.id,
            Classroom.is_active == False,
            Classroom.deactivated_at.isnot(None),
        )
        .order_by(Classroom.deactivated_at.desc())
        .limit(6)
        .all()
    ):
        activity.append(
            {
                "type": "class_deactivated",
                "label": f'Klasa "{classroom.name}" u çaktivizua',
                "detail": "E ruajtur te Klasat jo aktive",
                "created_at": classroom.deactivated_at,
                "href": "/inactive-classrooms",
            }
        )

    activity.sort(key=lambda item: item["created_at"], reverse=True)

    return {
        "summary": {
            "concepts_need_attention": sum(1 for item in weak_concepts if item["accuracy"] < 60),
            "students_below_60": sum(1 for item in low_students if item["accuracy"] < 60),
            "weakest_classroom": weakest_classroom,
        },
        "weak_concepts": weak_concepts[:5],
        "students_need_attention": low_students[:5],
        "recent_tests": recent_tests,
        "recent_activity": activity[:8],
    }
