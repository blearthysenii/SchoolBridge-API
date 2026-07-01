from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User
from app.models.classroom import Classroom
from app.models.student import Student
from app.models.result import Result
from app.models.question import Question
from app.models.concept import Concept
from app.models.subject import Subject
from app.utils.security import require_teacher
from app.services.analytics import get_test_analytics
from app.schemas.analytics import StudentAnalyticsResponse, TestAnalyticsResponse

router = APIRouter(prefix="/analytics", tags=["Analitika"])


@router.get("/student/{student_id}", response_model=StudentAnalyticsResponse)
def get_student_analytics(
    student_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher),
):
    student = (
        db.query(Student)
        .join(Classroom)
        .filter(
            Student.id == student_id,
            Classroom.teacher_id == current_user.id,
        )
        .first()
    )

    if not student:
        raise HTTPException(status_code=404, detail="Nxenesi nuk u gjet")

    rows = (
        db.query(Result, Question, Concept, Subject)
        .join(Question, Result.question_id == Question.id)
        .join(Concept, Question.concept_id == Concept.id)
        .join(Subject, Concept.subject_id == Subject.id)
        .filter(Result.student_id == student_id)
        .all()
    )

    concept_stats = {}

    for result, question, concept, subject in rows:
        key = concept.id

        if key not in concept_stats:
            concept_stats[key] = {
                "concept_id": concept.id,
                "concept_name": concept.name,
                "subject_id": subject.id,
                "subject_name": subject.name,
                "correct": 0,
                "incorrect": 0,
                "total": 0,
                "success_rate": 0,
                "is_gap": False,
            }

        concept_stats[key]["total"] += 1

        if result.is_correct:
            concept_stats[key]["correct"] += 1
        else:
            concept_stats[key]["incorrect"] += 1

    for concept in concept_stats.values():
        concept["success_rate"] = round(
            (concept["correct"] / concept["total"]) * 100
        )

        concept["is_gap"] = concept["success_rate"] < 60

    total_results = len(rows)
    total_correct = sum(1 for result, _, _, _ in rows if result.is_correct)
    total_incorrect = total_results - total_correct

    overall_success_rate = (
        round((total_correct / total_results) * 100)
        if total_results > 0
        else 0
    )

    gaps = [
        concept for concept in concept_stats.values()
        if concept["is_gap"]
    ]

    return {
        "student_id": student.id,
        "student_name": student.full_name,
        "parent_phone": student.parent_phone,
        "final_grade": student.final_grade,
        "total_results": total_results,
        "correct": total_correct,
        "incorrect": total_incorrect,
        "success_rate": overall_success_rate,
        "concepts": list(concept_stats.values()),
        "learning_gaps": gaps,
    }


@router.get("/test/{test_id}", response_model=TestAnalyticsResponse)
def get_test_analytics_endpoint(
    test_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher),
):
    return get_test_analytics(test_id, db, current_user)
