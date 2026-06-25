from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User
from app.models.classroom import Classroom
from app.models.subject import Subject
from app.schemas.subject import SubjectCreate, SubjectUpdate, SubjectResponse
from app.schemas.common import MessageResponse
from app.utils.security import require_teacher
from app.models.concept import Concept
from app.models.test import Test

router = APIRouter(prefix="/subjects", tags=["Subjects"])


@router.post("/", response_model=SubjectResponse, status_code=201)
def create_subject(
    subject_data: SubjectCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher),
):
    classroom = db.query(Classroom).filter(
        Classroom.id == subject_data.classroom_id,
        Classroom.teacher_id == current_user.id,
    ).first()

    if not classroom:
        raise HTTPException(status_code=404, detail="Klasa nuk u gjet")

    existing_subject = db.query(Subject).filter(
        Subject.name == subject_data.name,
        Subject.classroom_id == subject_data.classroom_id,
    ).first()

    if existing_subject:
        raise HTTPException(
            status_code=400,
            detail="Nje lende me kete emer ekziston tashmë ne kete klase",
        )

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
    current_user: User = Depends(require_teacher),
):
    subjects = db.query(Subject).join(Classroom).filter(
        Classroom.teacher_id == current_user.id,
        Subject.is_active == True,
    ).all()

    return subjects


@router.get("/inactive", response_model=list[SubjectResponse])
def get_my_inactive_subjects(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher),
):
    return db.query(Subject).join(Classroom).filter(
        Classroom.teacher_id == current_user.id,
        Subject.is_active == False,
    ).all()


@router.get("/classroom/{classroom_id}", response_model=list[SubjectResponse])
def get_subjects_by_classroom(
    classroom_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher),
):
    classroom = db.query(Classroom).filter(
        Classroom.id == classroom_id,
        Classroom.teacher_id == current_user.id,
    ).first()

    if not classroom:
        raise HTTPException(status_code=404, detail="Klasa nuk u gjet")

    return db.query(Subject).filter(
        Subject.classroom_id == classroom_id,
        Subject.is_active == True,
    ).all()


@router.get("/{subject_id}", response_model=SubjectResponse)
def get_subject(
    subject_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher),
):
    subject = db.query(Subject).join(Classroom).filter(
        Subject.id == subject_id,
        Classroom.teacher_id == current_user.id,
    ).first()

    if not subject:
        raise HTTPException(status_code=404, detail="Lenda nuk u gjet")

    return subject


@router.put("/{subject_id}", response_model=SubjectResponse)
def update_subject(
    subject_id: int,
    subject_data: SubjectUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher),
):
    subject = db.query(Subject).join(Classroom).filter(
        Subject.id == subject_id,
        Classroom.teacher_id == current_user.id,
    ).first()

    if not subject:
        raise HTTPException(status_code=404, detail="Lenda nuk u gjet")

    existing_subject = db.query(Subject).filter(
        Subject.name == subject_data.name,
        Subject.classroom_id == subject.classroom_id,
        Subject.id != subject.id,
    ).first()

    if existing_subject:
        raise HTTPException(
            status_code=400,
            detail="Nje lende me kete emer ekziston tashmë ne kete klase",
        )

    subject.name = subject_data.name

    db.commit()
    db.refresh(subject)

    return subject


@router.patch("/{subject_id}/restore", response_model=SubjectResponse)
def restore_subject(
    subject_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher),
):
    subject = db.query(Subject).join(Classroom).filter(
        Subject.id == subject_id,
        Classroom.teacher_id == current_user.id,
    ).first()

    if not subject:
        raise HTTPException(status_code=404, detail="Lenda nuk u gjet")

    subject.is_active = True

    db.commit()
    db.refresh(subject)

    return subject


@router.delete("/{subject_id}", response_model=MessageResponse)
def delete_subject(
    subject_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher),
):
    subject = db.query(Subject).join(Classroom).filter(
        Subject.id == subject_id,
        Classroom.teacher_id == current_user.id,
    ).first()

    if not subject:
        raise HTTPException(status_code=404, detail="Lenda nuk u gjet")

    has_concepts = db.query(Concept).filter(Concept.subject_id == subject.id).first()
    has_tests = db.query(Test).filter(Test.subject_id == subject.id).first()

    if has_concepts or has_tests:
        subject.is_active = False
        db.commit()
        return {"message": "Lenda ka koncepte ose teste te lidhura, u be joaktive (jo e fshire)"}

    db.delete(subject)
    db.commit()

    return {"message": "Lenda u fshi me sukses"}