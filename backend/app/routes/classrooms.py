from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from datetime import datetime, timezone

from app.database import get_db
from app.models.user import User
from app.models.classroom import Classroom
from app.schemas.classroom import ClassroomCreate, ClassroomResponse
from app.schemas.common import MessageResponse
from app.utils.security import require_teacher

router = APIRouter(prefix="/classrooms", tags=["Classrooms"])


@router.post("/", response_model=ClassroomResponse, status_code=201)
def create_classroom(
    classroom_data: ClassroomCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher),
):
    if classroom_data.grade < 1 or classroom_data.grade > 5:
        raise HTTPException(
            status_code=400,
            detail="Grade must be between 1 and 5"
        )

    new_classroom = Classroom(
        name=classroom_data.name,
        grade=classroom_data.grade,
        description=classroom_data.description,
        teacher_id=current_user.id,
    )

    db.add(new_classroom)
    db.commit()
    db.refresh(new_classroom)

    return new_classroom


@router.get("/", response_model=list[ClassroomResponse])
def get_my_classrooms(
    active: bool = True,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher),
):
    return db.query(Classroom).filter(
        Classroom.teacher_id == current_user.id,
        Classroom.is_active == active,
    ).all()


@router.get("/{classroom_id}", response_model=ClassroomResponse)
def get_classroom(
    classroom_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher),
):
    classroom = db.query(Classroom).filter(
        Classroom.id == classroom_id,
        Classroom.teacher_id == current_user.id
    ).first()

    if not classroom:
        raise HTTPException(status_code=404, detail="Classroom not found")

    return classroom


@router.patch("/{classroom_id}/deactivate", response_model=ClassroomResponse)
def deactivate_classroom(
    classroom_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher),
):
    classroom = db.query(Classroom).filter(
        Classroom.id == classroom_id,
        Classroom.teacher_id == current_user.id
    ).first()

    if not classroom:
        raise HTTPException(status_code=404, detail="Classroom not found")

    classroom.is_active = False
    classroom.deactivated_at = datetime.now(timezone.utc).replace(tzinfo=None)

    db.commit()
    db.refresh(classroom)

    return classroom


@router.patch("/{classroom_id}/activate", response_model=ClassroomResponse)
def activate_classroom(
    classroom_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher),
):
    classroom = db.query(Classroom).filter(
        Classroom.id == classroom_id,
        Classroom.teacher_id == current_user.id
    ).first()

    if not classroom:
        raise HTTPException(status_code=404, detail="Classroom not found")

    classroom.is_active = True
    classroom.deactivated_at = None

    db.commit()
    db.refresh(classroom)

    return classroom


@router.delete("/{classroom_id}", response_model=MessageResponse)
def delete_classroom(
    classroom_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher),
):
    classroom = db.query(Classroom).filter(
        Classroom.id == classroom_id,
        Classroom.teacher_id == current_user.id
    ).first()

    if not classroom:
        raise HTTPException(status_code=404, detail="Classroom not found")

    classroom.is_active = False
    classroom.deactivated_at = datetime.now(timezone.utc).replace(tzinfo=None)
    db.commit()

    return {"message": "Classroom deactivated successfully"}
