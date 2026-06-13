from sqlalchemy import Column, Integer, Text, ForeignKey, DateTime
from sqlalchemy.orm import relationship
from datetime import datetime

from app.database import Base


class Question(Base):
    __tablename__ = "questions"

    id = Column(Integer, primary_key=True, index=True)

    question_text = Column(Text, nullable=False)

    test_id = Column(
        Integer,
        ForeignKey("tests.id"),
        nullable=False
    )

    concept_id = Column(
        Integer,
        ForeignKey("concepts.id"),
        nullable=False
    )

    created_at = Column(
        DateTime,
        default=datetime.utcnow
    )

    test = relationship("Test")
    concept = relationship("Concept")