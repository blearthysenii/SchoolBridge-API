from datetime import datetime, timezone

from sqlalchemy import CheckConstraint, Column, DateTime, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import relationship

from app.database import Base


def utcnow_naive():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class TestSession(Base):
    __tablename__ = "test_sessions"
    __table_args__ = (
        CheckConstraint(
            "status IN ('waiting', 'active', 'paused', 'ended')",
            name="ck_test_session_status",
        ),
        UniqueConstraint("session_code", name="uq_test_sessions_session_code"),
    )

    id = Column(Integer, primary_key=True, index=True)
    test_id = Column(Integer, ForeignKey("tests.id"), nullable=False, index=True)
    classroom_id = Column(Integer, ForeignKey("classrooms.id"), nullable=False, index=True)
    teacher_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    session_code = Column(String(12), nullable=False, index=True)
    status = Column(String(20), nullable=False, default="waiting", server_default="waiting", index=True)
    started_at = Column(DateTime, nullable=True)
    paused_at = Column(DateTime, nullable=True)
    resumed_at = Column(DateTime, nullable=True)
    ended_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=utcnow_naive, nullable=False)

    test = relationship("Test")
    classroom = relationship("Classroom")
    teacher = relationship("User")
    attempts = relationship(
        "StudentAttempt",
        back_populates="session",
        cascade="all, delete-orphan",
    )
