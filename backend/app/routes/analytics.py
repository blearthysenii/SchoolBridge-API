from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User
from app.models.classroom import Classroom
from app.models.student import Student
from app.utils.security import require_teacher
from app.services.analytics import get_test_analytics
from app.services.student_statistics import calculate_student_statistics
from app.schemas.analytics import StudentAnalyticsResponse, TestAnalyticsResponse

router = APIRouter(prefix="/analytics", tags=["Analitika"])


@router.get("/student/{student_id}", response_model=StudentAnalyticsResponse)
def get_student_analytics(
    student_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher),
):
    student = (
        db.query(Student)
        .join(Classroom)
        .filter(
            Student.id == student_id,
            Classroom.teacher_id == current_user.id,
        )
        .first()
    )

    if not student:
        raise HTTPException(status_code=404, detail="Nxenesi nuk u gjet")

    return calculate_student_statistics(student.id, db)


@router.get("/test/{test_id}", response_model=TestAnalyticsResponse)
def get_test_analytics_endpoint(
    test_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher),
):
    return get_test_analytics(test_id, db, current_user)
