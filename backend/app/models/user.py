from sqlalchemy import Column, Integer, String, Boolean, Date, DateTime
from app.database import Base


class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    full_name = Column(String(100), nullable=False)
    email = Column(String(100), unique=True, index=True, nullable=False)
    password = Column(String(255), nullable=False)
    role = Column(String(50), nullable=False, default="teacher")
    is_verified = Column(Boolean, default=False)
    verification_code = Column(String(10), nullable=True)
    verification_code_expires_at = Column(DateTime(timezone=True), nullable=True)
    date_birth = Column(Date, nullable=True)
