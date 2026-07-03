from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User
from app.models.student import Student
from app.models.classroom import Classroom
from app.schemas.student import StudentCreate, StudentUpdate, StudentResponse
from app.schemas.common import MessageResponse
from app.utils.security import require_teacher
from app.utils.student_code import generate_unique_student_code
from app.models.result import Result
from app.models.student_attempt import StudentAttempt

router = APIRouter(prefix="/students", tags=["Nxënësit"])


@router.post("/", response_model=StudentResponse, status_code=201)
def create_student(
    student_data: StudentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher),
):
    classroom = db.query(Classroom).filter(
        Classroom.id == student_data.classroom_id,
        Classroom.teacher_id == current_user.id,
    ).first()

    if not classroom:
        raise HTTPException(status_code=404, detail="Klasa nuk u gjet")

    existing_student = db.query(Student).filter(
        Student.personal_number == student_data.personal_number,
        Student.classroom_id == student_data.classroom_id,
    ).first()

    if existing_student:
        raise HTTPException(
            status_code=400,
            detail="Nje nxenes me kete numer personal ekziston tashmë ne kete klase",
        )

    new_student = Student(
        full_name=student_data.full_name,
        student_code=generate_unique_student_code(db),
        personal_number=student_data.personal_number,
        parent_phone=student_data.parent_phone,
        final_grade=student_data.final_grade,
        date_birth=student_data.date_birth,
        classroom_id=student_data.classroom_id,
    )

    db.add(new_student)
    db.commit()
    db.refresh(new_student)

    return new_student


@router.get("/", response_model=list[StudentResponse])
def get_my_students(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher),
):
    students = db.query(Student).join(Classroom).filter(
        Classroom.teacher_id == current_user.id,
        Student.is_active == True,
    ).all()

    return students


@router.get("/inactive", response_model=list[StudentResponse])
def get_my_inactive_students(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher),
):
    return db.query(Student).join(Classroom).filter(
        Classroom.teacher_id == current_user.id,
        Student.is_active == False,
    ).all()


@router.get("/classroom/{classroom_id}", response_model=list[StudentResponse])
def get_students_by_classroom(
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

    return db.query(Student).filter(
        Student.classroom_id == classroom_id,
        Student.is_active == True,
    ).all()


@router.get("/{student_id}", response_model=StudentResponse)
def get_student(
    student_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher),
):
    student = db.query(Student).join(Classroom).filter(
        Student.id == student_id,
        Classroom.teacher_id == current_user.id,
    ).first()

    if not student:
        raise HTTPException(status_code=404, detail="Nxenesi nuk u gjet")

    return student


@router.put("/{student_id}", response_model=StudentResponse)
def update_student(
    student_id: int,
    student_data: StudentUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher),
):
    student = db.query(Student).join(Classroom).filter(
        Student.id == student_id,
        Classroom.teacher_id == current_user.id,
    ).first()

    if not student:
        raise HTTPException(status_code=404, detail="Nxenesi nuk u gjet")

    if student_data.personal_number is not None:
        existing_student = db.query(Student).filter(
            Student.personal_number == student_data.personal_number,
            Student.classroom_id == student.classroom_id,
            Student.id != student.id,
        ).first()

        if existing_student:
            raise HTTPException(
                status_code=400,
                detail="Nje nxenes me kete numer personal ekziston tashmë ne kete klase",
            )

        student.personal_number = student_data.personal_number

    if student_data.full_name is not None:
        student.full_name = student_data.full_name

    if student_data.date_birth is not None:
        student.date_birth = student_data.date_birth

    if "parent_phone" in student_data.model_fields_set:
        student.parent_phone = student_data.parent_phone

    if "final_grade" in student_data.model_fields_set:
        student.final_grade = student_data.final_grade

    db.commit()
    db.refresh(student)

    return student


@router.patch("/{student_id}/deactivate", response_model=StudentResponse)
def deactivate_student(
    student_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher),
):
    student = db.query(Student).join(Classroom).filter(
        Student.id == student_id,
        Classroom.teacher_id == current_user.id,
    ).first()

    if not student:
        raise HTTPException(status_code=404, detail="Nxenesi nuk u gjet")

    student.is_active = False

    db.commit()
    db.refresh(student)

    return student


@router.patch("/{student_id}/activate", response_model=StudentResponse)
def activate_student(
    student_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher),
):
    student = db.query(Student).join(Classroom).filter(
        Student.id == student_id,
        Classroom.teacher_id == current_user.id,
    ).first()

    if not student:
        raise HTTPException(status_code=404, detail="Nxenesi nuk u gjet")

    student.is_active = True

    db.commit()
    db.refresh(student)

    return student


@router.delete("/{student_id}", response_model=MessageResponse)
def delete_student(
    student_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher),
):
    student = db.query(Student).join(Classroom).filter(
        Student.id == student_id,
        Classroom.teacher_id == current_user.id,
    ).first()

    if not student:
        raise HTTPException(status_code=404, detail="Nxenesi nuk u gjet")

    has_offline_results = db.query(Result).filter(Result.student_id == student.id).first()
    has_online_attempts = db.query(StudentAttempt).filter(
        StudentAttempt.student_id == student.id,
    ).first()

    if has_offline_results or has_online_attempts:
        raise HTTPException(
            status_code=400,
            detail="Nxenesi nuk mund te fshihet sepse ka rezultate. Perdor /deactivate per ta bere joaktiv.",
        )

    db.delete(student)
    db.commit()

    return {"message": "Nxenesi u fshi me sukses"}
