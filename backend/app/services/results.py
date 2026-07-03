from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models.classroom import Classroom
from app.models.question import Question
from app.models.result import Result
from app.models.student import Student
from app.models.test import Test
from app.models.user import User
from app.schemas.result import BatchResultCreate
from app.services.student_statistics import calculate_student_statistics


def submit_batch_results(
    batch_data: BatchResultCreate,
    db: Session,
    current_user: User,
) -> dict:
    student = (
        db.query(Student)
        .join(Classroom)
        .filter(
            Student.id == batch_data.student_id,
            Classroom.teacher_id == current_user.id,
        )
        .first()
    )
    if not student:
        raise HTTPException(status_code=404, detail="Nxënësi nuk u gjet")

    test = (
        db.query(Test)
        .join(Classroom)
        .filter(
            Test.id == batch_data.test_id,
            Classroom.teacher_id == current_user.id,
        )
        .first()
    )
    if not test:
        raise HTTPException(status_code=404, detail="Testi nuk u gjet")

    if student.classroom_id != test.classroom_id:
        raise HTTPException(
            status_code=400,
            detail="Nxenesi nuk i perket klases se ketij testi",
        )

    # Mbrojtje ndaj pyetjeve të përsëritura brenda të njëjtit dorëzim
    submitted_question_ids = [a.question_id for a in batch_data.answers]
    if len(submitted_question_ids) != len(set(submitted_question_ids)):
        raise HTTPException(
            status_code=400,
            detail="Ka pyetje të përsëritura në dorëzim",
        )

    # Verifiko që të gjitha pyetjet i përkasin testit
    valid_questions = (
        db.query(Question)
        .filter(
            Question.id.in_(submitted_question_ids),
            Question.test_id == batch_data.test_id,
        )
        .all()
    )
    valid_question_ids = {q.id for q in valid_questions}
    invalid_ids = set(submitted_question_ids) - valid_question_ids
    if invalid_ids:
        raise HTTPException(
            status_code=400,
            detail=f"Pyetjet nuk u gjetën në test: {sorted(invalid_ids)}",
        )

    # Mbrojtje ndaj ridorëzimit për pyetje që kanë tashmë përgjigje
    existing = (
        db.query(Result)
        .filter(
            Result.student_id == batch_data.student_id,
            Result.question_id.in_(submitted_question_ids),
        )
        .all()
    )
    if existing:
        duplicate_question_ids = sorted({r.question_id for r in existing})
        raise HTTPException(
            status_code=400,
            detail=f"Rezultatet ekzistojnë tashmë për pyetjet: {duplicate_question_ids}",
        )

    new_results = [
        Result(
            student_id=batch_data.student_id,
            question_id=answer.question_id,
            is_correct=answer.is_correct,
        )
        for answer in batch_data.answers
    ]

    db.add_all(new_results)
    db.flush()
    calculate_student_statistics(batch_data.student_id, db)
    db.commit()
    for result in new_results:
        db.refresh(result)

    total = len(new_results)
    correct = sum(1 for r in new_results if r.is_correct)

    return {
        "submitted": total,
        "correct": correct,
        "incorrect": total - correct,
        "score": round((correct / total) * 100) if total > 0 else 0,
        "results": new_results,
    }
