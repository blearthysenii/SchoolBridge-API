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
from app.schemas.analytics import ClassroomAnalyticsResponse

router = APIRouter(prefix="/analytics/classroom", tags=["Analitika e klasës"])


@router.get("/{classroom_id}", response_model=ClassroomAnalyticsResponse)
def get_classroom_analytics(
    classroom_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher),
):
    classroom = (
        db.query(Classroom)
        .filter(
            Classroom.id == classroom_id,
            Classroom.teacher_id == current_user.id,
        )
        .first()
    )

    if not classroom:
        raise HTTPException(status_code=404, detail="Klasa nuk u gjet")

    students = db.query(Student).filter(
        Student.classroom_id == classroom_id
    ).all()

    rows = (
        db.query(Result, Student, Question, Concept, Subject)
        .join(Student, Result.student_id == Student.id)
        .join(Question, Result.question_id == Question.id)
        .join(Concept, Question.concept_id == Concept.id)
        .join(Subject, Concept.subject_id == Subject.id)
        .filter(Student.classroom_id == classroom_id)
        .all()
    )

    total_results = len(rows)
    correct = sum(1 for result, _, _, _, _ in rows if result.is_correct)
    incorrect = total_results - correct

    success_rate = (
        round((correct / total_results) * 100)
        if total_results > 0
        else 0
    )

    concept_stats = {}

    for result, student, question, concept, subject in rows:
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

    learning_gaps = [
        concept for concept in concept_stats.values()
        if concept["is_gap"]
    ]

    return {
        "classroom_id": classroom.id,
        "classroom_name": classroom.name,
        "grade": classroom.grade,
        "total_students": len(students),
        "total_results": total_results,
        "correct": correct,
        "incorrect": incorrect,
        "success_rate": success_rate,
        "concepts": list(concept_stats.values()),
        "learning_gaps": learning_gaps,
    }
