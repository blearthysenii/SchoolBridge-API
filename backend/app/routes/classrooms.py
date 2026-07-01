from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from datetime import datetime, timezone

from app.database import get_db
from app.models.user import User
from app.models.classroom import Classroom
from app.schemas.classroom import ClassroomCreate, ClassroomResponse, ClassroomUpdate
from app.schemas.common import MessageResponse
from app.utils.security import require_teacher

router = APIRouter(prefix="/classrooms", tags=["Klasat"])

SCHOOL_MONTHS = (
    "Shtator",
    "Tetor",
    "Nëntor",
    "Dhjetor",
    "Janar",
    "Shkurt",
    "Mars",
    "Prill",
    "Maj",
    "Qershor",
    "Korrik",
    "Gusht",
)

CALENDAR_MONTH_ORDER = {
    "Janar": 1,
    "Shkurt": 2,
    "Mars": 3,
    "Prill": 4,
    "Maj": 5,
    "Qershor": 6,
    "Korrik": 7,
    "Gusht": 8,
    "Shtator": 9,
    "Tetor": 10,
    "Nëntor": 11,
    "Dhjetor": 12,
}


def validate_grade(grade: int) -> None:
    if grade < 1 or grade > 5:
        raise HTTPException(
            status_code=400,
            detail="Viti duhet të jetë nga 1 deri në 5"
        )


def validate_school_month(month: str) -> None:
    if month not in SCHOOL_MONTHS:
        raise HTTPException(
            status_code=400,
            detail="Muaji nuk është valid"
        )


def validate_period(
    start_month: str,
    start_year: int,
    end_month: str,
    end_year: int,
) -> None:
    validate_school_month(start_month)
    validate_school_month(end_month)

    if start_year <= 0 or end_year <= 0:
        raise HTTPException(
            status_code=400,
            detail="Viti i fillimit dhe mbarimit duhet të jetë valid"
        )

    start_key = (start_year, CALENDAR_MONTH_ORDER[start_month])
    end_key = (end_year, CALENDAR_MONTH_ORDER[end_month])

    if end_key < start_key:
        raise HTTPException(
            status_code=400,
            detail="Data e mbarimit nuk mund të jetë para datës së fillimit"
        )


@router.post("/", response_model=ClassroomResponse, status_code=201)
def create_classroom(
    classroom_data: ClassroomCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher),
):
    validate_grade(classroom_data.grade)
    validate_period(
        classroom_data.start_month,
        classroom_data.start_year,
        classroom_data.end_month,
        classroom_data.end_year,
    )

    new_classroom = Classroom(
        name=classroom_data.name,
        grade=classroom_data.grade,
        description=classroom_data.description,
        start_month=classroom_data.start_month,
        start_year=classroom_data.start_year,
        end_month=classroom_data.end_month,
        end_year=classroom_data.end_year,
        teacher_id=current_user.id,
    )

    db.add(new_classroom)
    db.commit()
    db.refresh(new_classroom)

    return new_classroom


@router.put("/{classroom_id}", response_model=ClassroomResponse)
def update_classroom(
    classroom_id: int,
    classroom_data: ClassroomUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher),
):
    classroom = db.query(Classroom).filter(
        Classroom.id == classroom_id,
        Classroom.teacher_id == current_user.id
    ).first()

    if not classroom:
        raise HTTPException(status_code=404, detail="Klasa nuk u gjet")

    update_data = classroom_data.dict(exclude_unset=True)

    if "grade" in update_data and update_data["grade"] is not None:
        validate_grade(update_data["grade"])

    period_fields = {"start_month", "start_year", "end_month", "end_year"}
    if period_fields.intersection(update_data):
        start_month = update_data.get("start_month", classroom.start_month)
        start_year = update_data.get("start_year", classroom.start_year)
        end_month = update_data.get("end_month", classroom.end_month)
        end_year = update_data.get("end_year", classroom.end_year)

        if None in (start_month, start_year, end_month, end_year):
            raise HTTPException(
                status_code=400,
                detail="Fillimi dhe përfundimi i vitit shkollor janë të detyrueshme"
            )

        validate_period(start_month, start_year, end_month, end_year)

    for field, value in update_data.items():
        setattr(classroom, field, value)

    db.commit()
    db.refresh(classroom)

    return classroom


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
        raise HTTPException(status_code=404, detail="Klasa nuk u gjet")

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
        raise HTTPException(status_code=404, detail="Klasa nuk u gjet")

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
        raise HTTPException(status_code=404, detail="Klasa nuk u gjet")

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
        raise HTTPException(status_code=404, detail="Klasa nuk u gjet")

    classroom.is_active = False
    classroom.deactivated_at = datetime.now(timezone.utc).replace(tzinfo=None)
    db.commit()

    return {"message": "Klasa u çaktivizua me sukses"}
