from sqlalchemy import Column, Integer, String, Text, ForeignKey, DateTime, CheckConstraint
from sqlalchemy.orm import relationship
from datetime import datetime, timezone

from app.database import Base


class Question(Base):
    __tablename__ = "questions"
    __table_args__ = (
        CheckConstraint("points >= 1", name="ck_question_points_positive"),
    )

    id = Column(Integer, primary_key=True, index=True)

    question_text = Column(Text, nullable=False)

    question_type = Column(String(30), nullable=False, default="multiple_choice")
    layout_position = Column(String(20), nullable=False, default="full")
    points = Column(Integer, nullable=False, default=1)
    expected_answer = Column(Text, nullable=True)

    test_id = Column(Integer, ForeignKey("tests.id"), nullable=False, index=True)
    concept_id = Column(Integer, ForeignKey("concepts.id"), nullable=False, index=True)

    created_at = Column(
        DateTime,
        default=lambda: datetime.now(timezone.utc).replace(tzinfo=None)
    )

    test = relationship("Test")
    concept = relationship("Concept")

    options = relationship(
        "QuestionOption",
        back_populates="question",
        cascade="all, delete-orphan"
    )
