from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User
from app.models.classroom import Classroom
from app.models.subject import Subject
from app.models.concept import Concept
from app.models.question import Question
from app.schemas.concept import ConceptCreate, ConceptUpdate, ConceptResponse
from app.schemas.common import MessageResponse
from app.utils.security import require_teacher

router = APIRouter(prefix="/concepts", tags=["Konceptet"])


@router.post("/", response_model=ConceptResponse, status_code=201)
def create_concept(
    concept_data: ConceptCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher),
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
        raise HTTPException(status_code=404, detail="Lenda nuk u gjet")

    existing_concept = db.query(Concept).filter(
        Concept.name == concept_data.name,
        Concept.subject_id == concept_data.subject_id,
    ).first()

    if existing_concept:
        raise HTTPException(
            status_code=400,
            detail="Nje koncept me kete emer ekziston tashmë ne kete lende",
        )

    new_concept = Concept(
        name=concept_data.name,
        subject_id=concept_data.subject_id,
    )

    db.add(new_concept)
    db.commit()
    db.refresh(new_concept)

    return new_concept


@router.get("/", response_model=list[ConceptResponse])
def get_my_concepts(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher),
):
    return (
        db.query(Concept)
        .join(Subject)
        .join(Classroom)
        .filter(
            Classroom.teacher_id == current_user.id,
            Concept.is_active == True,
        )
        .all()
    )


@router.get("/subject/{subject_id}", response_model=list[ConceptResponse])
def get_concepts_by_subject(
    subject_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher),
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
        raise HTTPException(status_code=404, detail="Lenda nuk u gjet")

    return db.query(Concept).filter(
        Concept.subject_id == subject_id,
        Concept.is_active == True,
    ).all()


@router.get("/inactive", response_model=list[ConceptResponse])
def get_my_inactive_concepts(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher),
):
    return (
        db.query(Concept)
        .join(Subject)
        .join(Classroom)
        .filter(
            Classroom.teacher_id == current_user.id,
            Concept.is_active == False,
        )
        .all()
    )


@router.get("/{concept_id}", response_model=ConceptResponse)
def get_concept(
    concept_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher),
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
        raise HTTPException(status_code=404, detail="Koncepti nuk u gjet")

    return concept


@router.put("/{concept_id}", response_model=ConceptResponse)
def update_concept(
    concept_id: int,
    concept_data: ConceptUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher),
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
        raise HTTPException(status_code=404, detail="Koncepti nuk u gjet")

    existing_concept = db.query(Concept).filter(
        Concept.name == concept_data.name,
        Concept.subject_id == concept.subject_id,
        Concept.id != concept.id,
    ).first()

    if existing_concept:
        raise HTTPException(
            status_code=400,
            detail="Nje koncept me kete emer ekziston tashmë ne kete lende",
        )

    concept.name = concept_data.name

    db.commit()
    db.refresh(concept)

    return concept


@router.patch("/{concept_id}/restore", response_model=ConceptResponse)
def restore_concept(
    concept_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher),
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
        raise HTTPException(status_code=404, detail="Koncepti nuk u gjet")

    concept.is_active = True

    db.commit()
    db.refresh(concept)

    return concept


@router.delete("/{concept_id}", response_model=MessageResponse)
def delete_concept(
    concept_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher),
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
        raise HTTPException(status_code=404, detail="Koncepti nuk u gjet")

    if db.query(Question).filter(Question.concept_id == concept.id).first():
        concept.is_active = False
        db.commit()
        return {"message": "Koncepti ka pyetje te lidhura, u be joaktiv (jo i fshire)"}

    db.delete(concept)
    db.commit()

    return {"message": "Koncepti u fshi me sukses"}
