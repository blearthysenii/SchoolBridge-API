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
from app.models.question_option import QuestionOption

from app.schemas.question import QuestionCreate, QuestionResponse
from app.utils.security import require_teacher

router = APIRouter(
    prefix="/questions",
    tags=["Questions"]
)


@router.post("/", response_model=QuestionResponse)
def create_question(
    question_data: QuestionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher),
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
        raise HTTPException(status_code=404, detail="Testi nuk u gjet")

    concept = (
        db.query(Concept)
        .filter(Concept.id == question_data.concept_id)
        .first()
    )

    if not concept:
        raise HTTPException(status_code=404, detail="Koncepti nuk u gjet")

    if question_data.points < 1:
        raise HTTPException(
            status_code=400,
            detail="Piket duhet te jene se paku 1"
        )

    if question_data.question_type == "multiple_choice":
        if len(question_data.options) < 2:
            raise HTTPException(
                status_code=400,
                detail="Pyetja me opsione duhet te kete te pakten dy opsione"
            )

        correct_options = [
            option for option in question_data.options if option.is_correct
        ]

        if len(correct_options) != 1:
            raise HTTPException(
                status_code=400,
                detail="Duhet te zgjedhet saktesisht nje pergjigje e sakte"
            )

    if question_data.question_type in ["short_answer", "essay"]:
        if len(question_data.options) > 0:
            raise HTTPException(
                status_code=400,
                detail="Ky lloj pyetje nuk duhet te kete opsione"
            )

    if question_data.question_type == "true_false":
        if len(question_data.options) != 2:
            raise HTTPException(
                status_code=400,
                detail="Pyetja e vertete/e gabuar duhet te kete saktesisht dy opsione"
            )

        correct_options = [
            option for option in question_data.options if option.is_correct
        ]

        if len(correct_options) != 1:
            raise HTTPException(
                status_code=400,
                detail="Duhet te zgjedhet saktesisht nje pergjigje e sakte"
            )

    try:
        new_question = Question(
            question_text=question_data.question_text,
            test_id=question_data.test_id,
            concept_id=question_data.concept_id,
            question_type=question_data.question_type,
            layout_position=question_data.layout_position,
            points=question_data.points,
        )

        db.add(new_question)
        db.flush()

        for option in question_data.options:
            new_option = QuestionOption(
                question_id=new_question.id,
                option_text=option.option_text,
                is_correct=option.is_correct,
            )
            db.add(new_option)

        db.commit()
        db.refresh(new_question)

        return new_question

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Gabim gjate krijimit te pyetjes"
        )


@router.get("/test/{test_id}", response_model=list[QuestionResponse])
def get_questions_by_test(
    test_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher),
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
        raise HTTPException(status_code=404, detail="Testi nuk u gjet")

    return db.query(Question).filter(
        Question.test_id == test_id
    ).all()


@router.get("/student/{student_id}")
def get_questions_by_student(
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
            "question_type": question.question_type,
            "layout_position": question.layout_position,
            "points": question.points,
        }
        for question, concept, subject in questions
    ]


@router.put("/{question_id}", response_model=QuestionResponse)
def update_question(
    question_id: int,
    question_data: QuestionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher),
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
        raise HTTPException(status_code=404, detail="Pyetja nuk u gjet")

    concept = db.query(Concept).filter(
        Concept.id == question_data.concept_id
    ).first()

    if not concept:
        raise HTTPException(status_code=404, detail="Koncepti nuk u gjet")

    if question_data.points < 1:
        raise HTTPException(status_code=400, detail="Piket duhet te jene se paku 1")

    if question_data.question_type == "multiple_choice":
        if len(question_data.options) < 2:
            raise HTTPException(
                status_code=400,
                detail="Pyetja me opsione duhet te kete te pakten dy opsione"
            )

        correct_options = [
            option for option in question_data.options if option.is_correct
        ]

        if len(correct_options) != 1:
            raise HTTPException(
                status_code=400,
                detail="Duhet te zgjedhet saktesisht nje pergjigje e sakte"
            )

    if question_data.question_type in ["short_answer", "essay"]:
        if len(question_data.options) > 0:
            raise HTTPException(
                status_code=400,
                detail="Ky lloj pyetje nuk duhet te kete opsione"
            )

    if question_data.question_type == "true_false":
        if len(question_data.options) != 2:
            raise HTTPException(
                status_code=400,
                detail="Pyetja e vertete/e gabuar duhet te kete saktesisht dy opsione"
            )

        correct_options = [
            option for option in question_data.options if option.is_correct
        ]

        if len(correct_options) != 1:
            raise HTTPException(
                status_code=400,
                detail="Duhet te zgjedhet saktesisht nje pergjigje e sakte"
            )

    try:
        question.question_text = question_data.question_text
        question.test_id = question_data.test_id
        question.concept_id = question_data.concept_id
        question.question_type = question_data.question_type
        question.layout_position = question_data.layout_position
        question.points = question_data.points

        db.query(QuestionOption).filter(
            QuestionOption.question_id == question.id
        ).delete()

        for option in question_data.options:
            new_option = QuestionOption(
                question_id=question.id,
                option_text=option.option_text,
                is_correct=option.is_correct,
            )
            db.add(new_option)

        db.commit()
        db.refresh(question)

        return question

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Gabim gjate perditesimit te pyetjes"
        )


@router.delete("/{question_id}")
def delete_question(
    question_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher),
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
        raise HTTPException(status_code=404, detail="Pyetja nuk u gjet")

    has_results = db.query(Result).filter(
        Result.question_id == question.id
    ).first()

    if has_results:
        raise HTTPException(
            status_code=400,
            detail="Pyetja nuk mund te fshihet sepse ka rezultate"
        )

    db.delete(question)
    db.commit()

    return {"message": "Pyetja u fshi me sukses"}