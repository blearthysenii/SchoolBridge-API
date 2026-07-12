from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User
from app.models.classroom import Classroom
from app.models.student import Student
from app.models.test import Test
from app.models.question import Question
from app.models.result import Result
from app.schemas.result import (
    ResultCreate,
    ResultResponse,
    ResultWithContextResponse,
    BatchResultCreate,
    BatchResultResponse,
    TestResultStateResponse,
    TestResultUpdateRequest,
)
from app.schemas.common import MessageResponse
from app.services.results import get_test_result_state, submit_batch_results, update_test_results
from app.services.student_statistics import calculate_student_statistics
from app.utils.security import require_teacher
from app.models.concept import Concept
from app.models.subject import Subject

router = APIRouter(prefix="/results", tags=["Rezultatet"])


@router.post("/", response_model=ResultResponse, status_code=201)
def create_result(
    result_data: ResultCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher),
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
        raise HTTPException(status_code=404, detail="Nxenesi nuk u gjet")

    question = (
        db.query(Question)
        .join(Test)
        .join(Classroom)
        .filter(
            Question.id == result_data.question_id,
            Classroom.teacher_id == current_user.id,
            Test.classroom_id == student.classroom_id,
        )
        .first()
    )

    if not question:
        raise HTTPException(status_code=404, detail="Pyetja nuk u gjet")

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
            detail="Rezultati ekziston tashmë per kete nxenes dhe pyetje",
        )

    new_result = Result(
        student_id=result_data.student_id,
        question_id=result_data.question_id,
        is_correct=result_data.is_correct,
    )

    db.add(new_result)
    db.flush()
    calculate_student_statistics(result_data.student_id, db)
    db.commit()
    db.refresh(new_result)

    return new_result


@router.post("/batch", response_model=BatchResultResponse, status_code=201)
def create_batch_results(
    batch_data: BatchResultCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher),
):
    return submit_batch_results(batch_data, db, current_user)


@router.get("/", response_model=list[ResultResponse])
def get_my_results(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher),
):
    results = (
        db.query(Result)
        .join(Student)
        .join(Classroom)
        .filter(Classroom.teacher_id == current_user.id)
        .all()
    )

    return results


@router.get("/student/{student_id}", response_model=list[ResultWithContextResponse])
def get_results_by_student(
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


@router.get("/test/{test_id}/student/{student_id}", response_model=TestResultStateResponse)
def get_results_by_student_and_test(
    test_id: int,
    student_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher),
):
    return get_test_result_state(student_id, test_id, db, current_user)


@router.put("/test/{test_id}/student/{student_id}", response_model=TestResultStateResponse)
def update_results_by_student_and_test(
    test_id: int,
    student_id: int,
    update_data: TestResultUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher),
):
    return update_test_results(student_id, test_id, update_data, db, current_user)


@router.delete("/{result_id}", response_model=MessageResponse)
def delete_result(
    result_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher),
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
        raise HTTPException(status_code=404, detail="Rezultati nuk u gjet")

    db.delete(result)
    db.commit()

    return {"message": "Rezultati u fshi me sukses"}
