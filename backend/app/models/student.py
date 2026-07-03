from sqlalchemy import Column, Integer, String, ForeignKey, Date, DateTime, Boolean, UniqueConstraint
from sqlalchemy.orm import relationship
from datetime import datetime, timezone

from app.database import Base


class Student(Base):
    __tablename__ = "students"
    __table_args__ = (
        UniqueConstraint("classroom_id", "personal_number", name="uq_student_classroom_personal_number"),
        UniqueConstraint("student_code", name="uq_students_student_code"),
    )

    id = Column(Integer, primary_key=True, index=True)
    full_name = Column(String(100), nullable=False)
    student_code = Column(String(20), nullable=False, index=True)
    personal_number = Column(String(50), nullable=False)
    parent_phone = Column(String(30), nullable=True)
    final_grade = Column(Integer, nullable=True)
    date_birth = Column(Date, nullable=True)
    is_active = Column(Boolean, nullable=False, default=True, server_default="true", index=True)

    classroom_id = Column(Integer, ForeignKey("classrooms.id"), nullable=False, index=True)

    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None))

    classroom = relationship("Classroom")
