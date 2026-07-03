from datetime import datetime, timezone

from sqlalchemy import CheckConstraint, Column, DateTime, Float, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import relationship

from app.database import Base


def utcnow_naive():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class StudentAttempt(Base):
    __tablename__ = "student_attempts"
    __table_args__ = (
        CheckConstraint(
            "status IN ('joined', 'in_progress', 'submitted')",
            name="ck_student_attempt_status",
        ),
        UniqueConstraint("session_id", "student_id", name="uq_student_attempt_session_student"),
    )

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(Integer, ForeignKey("test_sessions.id"), nullable=False, index=True)
    test_id = Column(Integer, ForeignKey("tests.id"), nullable=False, index=True)
    student_id = Column(Integer, ForeignKey("students.id"), nullable=False, index=True)
    status = Column(String(20), nullable=False, default="joined", server_default="joined", index=True)
    score = Column(Integer, nullable=True)
    max_score = Column(Integer, nullable=True)
    percentage = Column(Float, nullable=True)
    started_at = Column(DateTime, nullable=True)
    submitted_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=utcnow_naive, nullable=False)

    session = relationship("TestSession", back_populates="attempts")
    test = relationship("Test")
    student = relationship("Student")
    answers = relationship(
        "StudentAnswer",
        back_populates="attempt",
        cascade="all, delete-orphan",
    )
