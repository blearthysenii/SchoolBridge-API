from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db

from app.models.user import User
from app.models.classroom import Classroom
from app.models.subject import Subject
from app.models.concept import Concept
from app.models.test import Test
from app.models.question import Question
from app.models.student import Student
from app.models.result import Result

from app.schemas.question import (
    QuestionCreate,
    QuestionResponse
)

from app.utils.security import get_current_user

router = APIRouter(
    prefix="/questions",
    tags=["Questions"]
)


@router.post("/", response_model=QuestionResponse)
def create_question(
    question_data: QuestionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    test = (
        db.query(Test)
        .join(Classroom)
        .filter(
            Test.id == question_data.test_id,
            Classroom.teacher_id == current_user.id,
        )
        .first()
    )

    if not test:
        raise HTTPException(
            status_code=404,
            detail="Test not found"
        )

    concept = db.query(Concept).filter(
        Concept.id == question_data.concept_id
    ).first()

    if not concept:
        raise HTTPException(
            status_code=404,
            detail="Concept not found"
        )

    new_question = Question(
        question_text=question_data.question_text,
        test_id=question_data.test_id,
        concept_id=question_data.concept_id,
    )

    db.add(new_question)
    db.commit()
    db.refresh(new_question)

    return new_question


@router.get("/test/{test_id}", response_model=list[QuestionResponse])
def get_questions_by_test(
    test_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    test = (
        db.query(Test)
        .join(Classroom)
        .filter(
            Test.id == test_id,
            Classroom.teacher_id == current_user.id,
        )
        .first()
    )

    if not test:
        raise HTTPException(
            status_code=404,
            detail="Test not found"
        )

    return db.query(Question).filter(
        Question.test_id == test_id
    ).all()


@router.get("/student/{student_id}")
def get_questions_by_student(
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

    questions = (
        db.query(Question, Concept, Subject)
        .join(Test, Question.test_id == Test.id)
        .join(Concept, Question.concept_id == Concept.id)
        .join(Subject, Concept.subject_id == Subject.id)
        .filter(Test.classroom_id == student.classroom_id)
        .all()
    )

    return [
        {
            "id": question.id,
            "question_text": question.question_text,
            "test_id": question.test_id,
            "concept_id": concept.id,
            "concept_name": concept.name,
            "subject_id": subject.id,
            "subject_name": subject.name,
        }
        for question, concept, subject in questions
    ]


@router.delete("/{question_id}")
def delete_question(
    question_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    question = (
        db.query(Question)
        .join(Test)
        .join(Classroom)
        .filter(
            Question.id == question_id,
            Classroom.teacher_id == current_user.id,
        )
        .first()
    )

    if not question:
        raise HTTPException(
            status_code=404,
            detail="Question not found"
        )

    has_results = db.query(Result).filter(
        Result.question_id == question.id
    ).first()

    if has_results:
        raise HTTPException(
            status_code=400,
            detail="Cannot delete question because it has results"
        )

    db.delete(question)
    db.commit()

    return {
        "message": "Question deleted successfully"
    }