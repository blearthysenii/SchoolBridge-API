from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User
from app.models.classroom import Classroom
from app.models.subject import Subject
from app.schemas.subject import SubjectCreate, SubjectResponse
from app.utils.security import get_current_user
from app.models.concept import Concept
from app.models.test import Test

router = APIRouter(prefix="/subjects", tags=["Subjects"])


@router.post("/", response_model=SubjectResponse)
def create_subject(
    subject_data: SubjectCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    classroom = db.query(Classroom).filter(
        Classroom.id == subject_data.classroom_id,
        Classroom.teacher_id == current_user.id,
    ).first()

    if not classroom:
        raise HTTPException(status_code=404, detail="Classroom not found")

    new_subject = Subject(
        name=subject_data.name,
        classroom_id=subject_data.classroom_id,
    )

    db.add(new_subject)
    db.commit()
    db.refresh(new_subject)

    return new_subject


@router.get("/", response_model=list[SubjectResponse])
def get_my_subjects(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    subjects = db.query(Subject).join(Classroom).filter(
        Classroom.teacher_id == current_user.id
    ).all()

    return subjects


@router.get("/classroom/{classroom_id}", response_model=list[SubjectResponse])
def get_subjects_by_classroom(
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

    return db.query(Subject).filter(
        Subject.classroom_id == classroom_id
    ).all()




@router.delete("/{subject_id}")
def delete_subject(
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

    has_concepts = db.query(Concept).filter(Concept.subject_id == subject.id).first()
    has_tests = db.query(Test).filter(Test.subject_id == subject.id).first()

    if has_concepts or has_tests:
        raise HTTPException(
            status_code=400,
            detail="Cannot delete subject because it has concepts or tests"
        )

    db.delete(subject)
    db.commit()

    return {"message": "Subject deleted successfully"}