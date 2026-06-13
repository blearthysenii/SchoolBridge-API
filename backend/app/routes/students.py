from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User
from app.models.student import Student
from app.models.classroom import Classroom
from app.schemas.student import StudentCreate, StudentResponse
from app.utils.security import get_current_user
from app.models.result import Result

router = APIRouter(prefix="/students", tags=["Students"])


@router.post("/", response_model=StudentResponse)
def create_student(
    student_data: StudentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    classroom = db.query(Classroom).filter(
        Classroom.id == student_data.classroom_id,
        Classroom.teacher_id == current_user.id,
    ).first()

    if not classroom:
        raise HTTPException(status_code=404, detail="Classroom not found")

    new_student = Student(
        full_name=student_data.full_name,
        personal_number=student_data.personal_number,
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
    current_user: User = Depends(get_current_user),
):
    students = db.query(Student).join(Classroom).filter(
        Classroom.teacher_id == current_user.id
    ).all()

    return students


@router.get("/classroom/{classroom_id}", response_model=list[StudentResponse])
def get_students_by_classroom(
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

    return db.query(Student).filter(Student.classroom_id == classroom_id).all()




@router.delete("/{student_id}")
def delete_student(
    student_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    student = db.query(Student).join(Classroom).filter(
        Student.id == student_id,
        Classroom.teacher_id == current_user.id,
    ).first()

    if not student:
        raise HTTPException(status_code=404, detail="Student not found")

    has_results = db.query(Result).filter(Result.student_id == student.id).first()

    if has_results:
        raise HTTPException(
            status_code=400,
            detail="Cannot delete student because this student has results"
        )

    db.delete(student)
    db.commit()

    return {"message": "Student deleted successfully"}