from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.models.concept import Concept
from app.models.question import Question
from app.models.result import Result
from app.models.student import Student
from app.models.student_answer import StudentAnswer
from app.models.student_attempt import StudentAttempt
from app.models.subject import Subject


def utcnow_naive() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def upsert_result_from_online_answer(
    student_id: int,
    answer: StudentAnswer,
    db: Session,
) -> Result | None:
    if answer.is_correct is None:
        return None

    result = db.query(Result).filter(
        Result.student_id == student_id,
        Result.question_id == answer.question_id,
    ).first()

    if result:
        result.is_correct = answer.is_correct
        result.created_at = answer.created_at or utcnow_naive()
        return result

    result = Result(
        student_id=student_id,
        question_id=answer.question_id,
        is_correct=answer.is_correct,
        created_at=answer.created_at or utcnow_naive(),
    )
    db.add(result)
    return result


def sync_online_attempt_to_results(
    attempt: StudentAttempt,
    db: Session,
) -> list[Result]:
    answers = db.query(StudentAnswer).filter(
        StudentAnswer.attempt_id == attempt.id,
    ).all()

    synced_results: list[Result] = []
    for answer in answers:
        result = upsert_result_from_online_answer(attempt.student_id, answer, db)
        if result:
            synced_results.append(result)

    db.flush()
    return synced_results


def calculate_student_statistics(student_id: int, db: Session) -> dict:
    student = db.query(Student).filter(Student.id == student_id).first()
    if not student:
        return {
            "student_id": student_id,
            "student_name": "",
            "parent_phone": None,
            "final_grade": None,
            "total_results": 0,
            "correct": 0,
            "incorrect": 0,
            "success_rate": 0,
            "concepts": [],
            "learning_gaps": [],
        }

    rows = (
        db.query(Result, Question, Concept, Subject)
        .join(Question, Result.question_id == Question.id)
        .join(Concept, Question.concept_id == Concept.id)
        .join(Subject, Concept.subject_id == Subject.id)
        .filter(Result.student_id == student_id)
        .all()
    )

    concept_stats: dict[int, dict] = {}
    for result, _question, concept, subject in rows:
        stats = concept_stats.setdefault(
            concept.id,
            {
                "concept_id": concept.id,
                "concept_name": concept.name,
                "subject_id": subject.id,
                "subject_name": subject.name,
                "correct": 0,
                "incorrect": 0,
                "total": 0,
                "success_rate": 0,
                "is_gap": False,
            },
        )
        stats["total"] += 1
        if result.is_correct:
            stats["correct"] += 1
        else:
            stats["incorrect"] += 1

    for concept in concept_stats.values():
        concept["success_rate"] = round(
            (concept["correct"] / concept["total"]) * 100
        ) if concept["total"] else 0
        concept["is_gap"] = concept["success_rate"] < 60

    total_results = len(rows)
    total_correct = sum(1 for result, _question, _concept, _subject in rows if result.is_correct)
    total_incorrect = total_results - total_correct
    success_rate = round((total_correct / total_results) * 100) if total_results else 0
    concepts = list(concept_stats.values())

    return {
        "student_id": student.id,
        "student_name": student.full_name,
        "parent_phone": student.parent_phone,
        "final_grade": student.final_grade,
        "total_results": total_results,
        "correct": total_correct,
        "incorrect": total_incorrect,
        "success_rate": success_rate,
        "concepts": concepts,
        "learning_gaps": [concept for concept in concepts if concept["is_gap"]],
    }
