from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User
from app.models.classroom import Classroom
from app.models.subject import Subject
from app.models.test import Test
from app.schemas.test import TestCreate, TestResponse
from app.utils.security import get_current_user
from app.models.question import Question

router = APIRouter(prefix="/tests", tags=["Tests"])


@router.post("/", response_model=TestResponse)
def create_test(
    test_data: TestCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    classroom = db.query(Classroom).filter(
        Classroom.id == test_data.classroom_id,
        Classroom.teacher_id == current_user.id,
    ).first()

    if not classroom:
        raise HTTPException(status_code=404, detail="Classroom not found")

    subject = db.query(Subject).filter(
        Subject.id == test_data.subject_id,
        Subject.classroom_id == test_data.classroom_id,
    ).first()

    if not subject:
        raise HTTPException(status_code=404, detail="Subject not found in this classroom")

    new_test = Test(
        title=test_data.title,
        classroom_id=test_data.classroom_id,
        subject_id=test_data.subject_id,
    )

    db.add(new_test)
    db.commit()
    db.refresh(new_test)

    return new_test


@router.get("/", response_model=list[TestResponse])
def get_my_tests(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    tests = db.query(Test).join(Classroom).filter(
        Classroom.teacher_id == current_user.id
    ).all()

    return tests


@router.get("/classroom/{classroom_id}", response_model=list[TestResponse])
def get_tests_by_classroom(
    classroom_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    classroom = db.query(Classroom).filter(
        Classroom.id == classroom_id,
        Classroom.teacher_id == current_user.id,
    ).first()

    if not classroom:
        raise HTTPException(status_code=404, detail="Classroom not found")

    return db.query(Test).filter(Test.classroom_id == classroom_id).all()


@router.get("/subject/{subject_id}", response_model=list[TestResponse])
def get_tests_by_subject(
    subject_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    subject = db.query(Subject).join(Classroom).filter(
        Subject.id == subject_id,
        Classroom.teacher_id == current_user.id,
    ).first()

    if not subject:
        raise HTTPException(status_code=404, detail="Subject not found")

    return db.query(Test).filter(Test.subject_id == subject_id).all()




@router.delete("/{test_id}")
def delete_test(
    test_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    test = db.query(Test).join(Classroom).filter(
        Test.id == test_id,
        Classroom.teacher_id == current_user.id,
    ).first()

    if not test:
        raise HTTPException(status_code=404, detail="Test not found")

    has_questions = db.query(Question).filter(Question.test_id == test.id).first()

    if has_questions:
        raise HTTPException(
            status_code=400,
            detail="Cannot delete test because it has questions"
        )

    db.delete(test)
    db.commit()

    return {"message": "Test deleted successfully"}


@router.get("/{test_id}", response_model=TestResponse)
def get_test(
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
        raise HTTPException(status_code=404, detail="Test not found")

    return test