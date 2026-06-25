from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User
from app.models.classroom import Classroom
from app.models.student import Student
from app.models.subject import Subject
from app.models.test import Test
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
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher),
):
    return db.query(Classroom).filter(
        Classroom.teacher_id == current_user.id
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

    if db.query(Student).filter(Student.classroom_id == classroom_id).first():
        raise HTTPException(
            status_code=400,
            detail="Cannot delete classroom because it has students",
        )

    if db.query(Subject).filter(Subject.classroom_id == classroom_id).first():
        raise HTTPException(
            status_code=400,
            detail="Cannot delete classroom because it has subjects",
        )

    if db.query(Test).filter(Test.classroom_id == classroom_id).first():
        raise HTTPException(
            status_code=400,
            detail="Cannot delete classroom because it has tests",
        )

    db.delete(classroom)
    db.commit()

    return {"message": "Classroom deleted successfully"}
