from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User
from app.models.classroom import Classroom
from app.models.student import Student
from app.models.test import Test
from app.models.question import Question
from app.models.result import Result
from app.schemas.result import ResultCreate, ResultResponse, BatchResultCreate, BatchResultResponse
from app.services.results import submit_batch_results
from app.utils.security import get_current_user
from app.models.concept import Concept
from app.models.subject import Subject

router = APIRouter(prefix="/results", tags=["Results"])


@router.post("/", response_model=ResultResponse)
def create_result(
    result_data: ResultCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    student = (
        db.query(Student)
        .join(Classroom)
        .filter(
            Student.id == result_data.student_id,
            Classroom.teacher_id == current_user.id,
        )
        .first()
    )

    if not student:
        raise HTTPException(status_code=404, detail="Student not found")

    question = (
        db.query(Question)
        .join(Test)
        .join(Classroom)
        .filter(
            Question.id == result_data.question_id,
            Classroom.teacher_id == current_user.id,
        )
        .first()
    )

    if not question:
        raise HTTPException(status_code=404, detail="Question not found")

    existing_result = (
        db.query(Result)
        .filter(
            Result.student_id == result_data.student_id,
            Result.question_id == result_data.question_id,
        )
        .first()
    )

    if existing_result:
        raise HTTPException(
            status_code=400,
            detail="Result already exists for this student and question",
        )

    new_result = Result(
        student_id=result_data.student_id,
        question_id=result_data.question_id,
        is_correct=result_data.is_correct,
    )

    db.add(new_result)
    db.commit()
    db.refresh(new_result)

    return new_result


@router.post("/batch", response_model=BatchResultResponse)
def create_batch_results(
    batch_data: BatchResultCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return submit_batch_results(batch_data, db, current_user)


@router.get("/", response_model=list[ResultResponse])
def get_my_results(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    results = (
        db.query(Result)
        .join(Student)
        .join(Classroom)
        .filter(Classroom.teacher_id == current_user.id)
        .all()
    )

    return results


@router.get("/student/{student_id}")
def get_results_by_student(
    student_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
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
        raise HTTPException(status_code=404, detail="Student not found")

    results = (
        db.query(Result, Question, Concept, Subject)
        .join(Question, Result.question_id == Question.id)
        .join(Concept, Question.concept_id == Concept.id)
        .join(Subject, Concept.subject_id == Subject.id)
        .filter(Result.student_id == student_id)
        .all()
    )

    return [
        {
            "id": result.id,
            "student_id": result.student_id,
            "question_id": result.question_id,
            "question_text": question.question_text,
            "concept_id": concept.id,
            "concept_name": concept.name,
            "subject_id": subject.id,
            "subject_name": subject.name,
            "is_correct": result.is_correct,
            "created_at": result.created_at,
        }
        for result, question, concept, subject in results
    ]


@router.delete("/{result_id}")
def delete_result(
    result_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = (
        db.query(Result)
        .join(Student)
        .join(Classroom)
        .filter(
            Result.id == result_id,
            Classroom.teacher_id == current_user.id,
        )
        .first()
    )

    if not result:
        raise HTTPException(status_code=404, detail="Result not found")

    db.delete(result)
    db.commit()

    return {"message": "Result deleted successfully"}