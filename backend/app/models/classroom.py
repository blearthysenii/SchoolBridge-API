from sqlalchemy import Column, Integer, String, ForeignKey, DateTime, CheckConstraint, Boolean
from sqlalchemy.orm import relationship
from datetime import datetime, timezone

from app.database import Base


class Classroom(Base):
    __tablename__ = "classrooms"
    __table_args__ = (
        CheckConstraint("grade >= 1 AND grade <= 5", name="ck_classroom_grade_range"),
    )

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    grade = Column(Integer, nullable=False)
    description = Column(String(255), nullable=True)
    start_month = Column(String(20), nullable=True)
    start_year = Column(Integer, nullable=True)
    end_month = Column(String(20), nullable=True)
    end_year = Column(Integer, nullable=True)
    is_active = Column(Boolean, nullable=False, default=True, server_default="true", index=True)

    teacher_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)

    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None))
    deactivated_at = Column(DateTime, nullable=True)

    teacher = relationship("User")
