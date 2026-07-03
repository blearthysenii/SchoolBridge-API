from datetime import datetime, timezone

from sqlalchemy import Boolean, CheckConstraint, Column, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import relationship

from app.database import Base


def utcnow_naive():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class StudentAnswer(Base):
    __tablename__ = "student_answers"
    __table_args__ = (
        UniqueConstraint("attempt_id", "question_id", name="uq_student_answer_attempt_question"),
        CheckConstraint("graded_by IN ('system', 'ai', 'teacher')", name="ck_student_answer_graded_by"),
    )

    id = Column(Integer, primary_key=True, index=True)
    attempt_id = Column(Integer, ForeignKey("student_attempts.id"), nullable=False, index=True)
    question_id = Column(Integer, ForeignKey("questions.id"), nullable=False, index=True)
    selected_option_id = Column(Integer, ForeignKey("question_options.id"), nullable=True, index=True)
    written_answer = Column(Text, nullable=True)
    is_correct = Column(Boolean, nullable=True)
    points_earned = Column(Integer, nullable=False, default=0, server_default="0")
    ai_feedback_for_teacher = Column(Text, nullable=True)
    ai_confidence = Column(Float, nullable=True)
    needs_teacher_review = Column(Boolean, nullable=False, default=False, server_default="false")
    teacher_points_override = Column(Integer, nullable=True)
    teacher_feedback_override = Column(Text, nullable=True)
    graded_by = Column(String(20), nullable=False, default="system", server_default="system")
    created_at = Column(DateTime, default=utcnow_naive, nullable=False)

    attempt = relationship("StudentAttempt", back_populates="answers")
    question = relationship("Question")
    selected_option = relationship("QuestionOption")
