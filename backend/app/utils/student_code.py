import random

from sqlalchemy.orm import Session

from app.models.student import Student


_CODE_RANDOM = random.SystemRandom()


def generate_unique_student_code(db: Session) -> str:
    for _ in range(100):
        code = str(_CODE_RANDOM.randint(100000, 999999))
        exists = db.query(Student.id).filter(Student.student_code == code).first()
        if not exists:
            return code

    raise RuntimeError("Nuk u gjenerua dot kod unik per nxenesin")
