from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db

from app.models.user import User
from app.models.classroom import Classroom
from app.models.subject import Subject
from app.models.concept import Concept

from app.schemas.concept import (
    ConceptCreate,
    ConceptResponse
)

from app.utils.security import get_current_user

router = APIRouter(
    prefix="/concepts",
    tags=["Concepts"]
)


@router.post("/", response_model=ConceptResponse)
def create_concept(
    concept_data: ConceptCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    subject = (
        db.query(Subject)
        .join(Classroom)
        .filter(
            Subject.id == concept_data.subject_id,
            Classroom.teacher_id == current_user.id,
        )
        .first()
    )

    if not subject:
        raise HTTPException(
            status_code=404,
            detail="Subject not found"
        )

    new_concept = Concept(
        name=concept_data.name,
        subject_id=concept_data.subject_id,
    )

    db.add(new_concept)
    db.commit()
    db.refresh(new_concept)

    return new_concept


@router.get("/subject/{subject_id}", response_model=list[ConceptResponse])
def get_concepts_by_subject(
    subject_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    subject = (
        db.query(Subject)
        .join(Classroom)
        .filter(
            Subject.id == subject_id,
            Classroom.teacher_id == current_user.id,
        )
        .first()
    )

    if not subject:
        raise HTTPException(
            status_code=404,
            detail="Subject not found"
        )

    return db.query(Concept).filter(
        Concept.subject_id == subject_id
    ).all()

@router.delete("/{concept_id}")
def delete_concept(
    concept_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    concept = (
        db.query(Concept)
        .join(Subject)
        .join(Classroom)
        .filter(
            Concept.id == concept_id,
            Classroom.teacher_id == current_user.id,
        )
        .first()
    )

    if not concept:
        raise HTTPException(
            status_code=404,
            detail="Concept not found"
        )

    db.delete(concept)
    db.commit()

    return {"message": "Concept deleted successfully"}