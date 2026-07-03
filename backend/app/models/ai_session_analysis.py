from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import relationship

from app.database import Base


def utcnow_naive():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class AiSessionAnalysis(Base):
    __tablename__ = "ai_session_analyses"
    __table_args__ = (
        UniqueConstraint("session_id", name="uq_ai_session_analysis_session_id"),
    )

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(Integer, ForeignKey("test_sessions.id"), nullable=False, index=True)
    teacher_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    analysis_text = Column(Text, nullable=False)
    model_name = Column(String(100), nullable=False)
    created_at = Column(DateTime, default=utcnow_naive, nullable=False)
    updated_at = Column(DateTime, default=utcnow_naive, onupdate=utcnow_naive, nullable=False)

    session = relationship("TestSession")
    teacher = relationship("User")
