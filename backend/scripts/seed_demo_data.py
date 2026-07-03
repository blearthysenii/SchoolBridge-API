from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.database import SessionLocal
from app.models.ai_session_analysis import AiSessionAnalysis
from app.models.classroom import Classroom
from app.models.concept import Concept
from app.models.question import Question
from app.models.question_option import QuestionOption
from app.models.result import Result
from app.models.student import Student
from app.models.student_answer import StudentAnswer
from app.models.student_attempt import StudentAttempt
from app.models.subject import Subject
from app.models.test import Test
from app.models.test_session import TestSession
from app.models.user import User
from app.utils.security import hash_password


def utcnow_naive() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def first_or_create(db, model, defaults: dict | None = None, **filters):
    existing = db.query(model).filter_by(**filters).first()
    if existing:
        return existing

    item = model(**filters, **(defaults or {}))
    db.add(item)
    db.flush()
    return item


def option(db, question: Question, text: str, is_correct: bool) -> QuestionOption:
    return first_or_create(
        db,
        QuestionOption,
        question_id=question.id,
        option_text=text,
        defaults={"is_correct": is_correct},
    )


def seed() -> None:
    db = SessionLocal()
    try:
        teacher = first_or_create(
            db,
            User,
            email="demo@schoolbridge.local",
            defaults={
                "full_name": "Arta Mësuesja",
                "password": hash_password("Demo12345!"),
                "role": "teacher",
                "is_verified": True,
            },
        )
        teacher.full_name = "Arta Mësuesja"
        teacher.password = hash_password("Demo12345!")
        teacher.role = "teacher"
        teacher.is_verified = True

        classroom = first_or_create(
            db,
            Classroom,
            teacher_id=teacher.id,
            name="Klasa 4A Demo",
            defaults={
                "grade": 4,
                "description": "Klasë demo për prezantim diplome",
                "start_month": "Shtator",
                "start_year": 2025,
                "end_month": "Qershor",
                "end_year": 2026,
                "is_active": True,
            },
        )
        classroom.grade = 4
        classroom.is_active = True

        students = [
            first_or_create(
                db,
                Student,
                student_code="DEMO001",
                defaults={
                    "full_name": "Elira Krasniqi",
                    "personal_number": "DEMO-PN-001",
                    "parent_phone": "+38344111222",
                    "final_grade": 5,
                    "classroom_id": classroom.id,
                    "is_active": True,
                },
            ),
            first_or_create(
                db,
                Student,
                student_code="DEMO002",
                defaults={
                    "full_name": "Arben Gashi",
                    "personal_number": "DEMO-PN-002",
                    "parent_phone": "+38344222333",
                    "final_grade": 4,
                    "classroom_id": classroom.id,
                    "is_active": True,
                },
            ),
            first_or_create(
                db,
                Student,
                student_code="DEMO003",
                defaults={
                    "full_name": "Lea Berisha",
                    "personal_number": "DEMO-PN-003",
                    "parent_phone": "+38344333444",
                    "final_grade": 3,
                    "classroom_id": classroom.id,
                    "is_active": True,
                },
            ),
        ]
        for student in students:
            student.classroom_id = classroom.id
            student.is_active = True

        subject = first_or_create(
            db,
            Subject,
            classroom_id=classroom.id,
            name="Gjuhë Angleze",
            defaults={"is_active": True},
        )
        subject.is_active = True

        vocabulary = first_or_create(
            db,
            Concept,
            subject_id=subject.id,
            name="Fjalori dhe përshkrimi",
            defaults={"is_active": True},
        )
        routine = first_or_create(
            db,
            Concept,
            subject_id=subject.id,
            name="Rutina ditore",
            defaults={"is_active": True},
        )
        vocabulary.is_active = True
        routine.is_active = True

        test = first_or_create(
            db,
            Test,
            classroom_id=classroom.id,
            subject_id=subject.id,
            title="Test demo - Personaliteti dhe rutina",
            defaults={"status": "published"},
        )
        test.status = "published"

        q1 = first_or_create(
            db,
            Question,
            test_id=test.id,
            question_text="Which word describes a person who is reserved and enjoys spending time alone?",
            defaults={
                "concept_id": vocabulary.id,
                "question_type": "multiple_choice",
                "points": 1,
            },
        )
        q1.concept_id = vocabulary.id
        q1.question_type = "multiple_choice"
        q1.points = 1
        q1_correct = option(db, q1, "Introvert", True)
        q1_wrong = option(db, q1, "Extrovert", False)
        q1_correct.is_correct = True
        q1_wrong.is_correct = False

        q2 = first_or_create(
            db,
            Question,
            test_id=test.id,
            question_text="Describe your daily routine in five sentences.",
            defaults={
                "concept_id": routine.id,
                "question_type": "essay",
                "expected_answer": "A clear paragraph describing a simple daily routine.",
                "points": 10,
            },
        )
        q2.concept_id = routine.id
        q2.question_type = "essay"
        q2.points = 10

        results = [
            (students[0], q1, True),
            (students[0], q2, True),
            (students[1], q1, True),
            (students[1], q2, False),
            (students[2], q1, False),
            (students[2], q2, False),
        ]
        for student, question, is_correct in results:
            result = first_or_create(
                db,
                Result,
                student_id=student.id,
                question_id=question.id,
                defaults={"is_correct": is_correct},
            )
            result.is_correct = is_correct

        session = first_or_create(
            db,
            TestSession,
            session_code="DEMO24",
            defaults={
                "test_id": test.id,
                "classroom_id": classroom.id,
                "teacher_id": teacher.id,
                "status": "ended",
                "started_at": utcnow_naive(),
                "ended_at": utcnow_naive(),
            },
        )
        session.test_id = test.id
        session.classroom_id = classroom.id
        session.teacher_id = teacher.id
        session.status = "ended"

        attempt = first_or_create(
            db,
            StudentAttempt,
            session_id=session.id,
            student_id=students[0].id,
            defaults={
                "test_id": test.id,
                "status": "submitted",
                "score": 10,
                "max_score": 11,
                "percentage": 90.9,
                "started_at": utcnow_naive(),
                "submitted_at": utcnow_naive(),
            },
        )
        attempt.test_id = test.id
        attempt.status = "submitted"
        attempt.score = 10
        attempt.max_score = 11
        attempt.percentage = 90.9

        answer1 = first_or_create(
            db,
            StudentAnswer,
            attempt_id=attempt.id,
            question_id=q1.id,
            defaults={
                "selected_option_id": q1_correct.id,
                "is_correct": True,
                "points_earned": 1,
                "ai_feedback_for_teacher": "Vlerësuar automatikisht: përgjigjja është e saktë.",
                "ai_confidence": 1.0,
                "graded_by": "system",
            },
        )
        answer1.selected_option_id = q1_correct.id
        answer1.is_correct = True
        answer1.points_earned = 1

        answer2 = first_or_create(
            db,
            StudentAnswer,
            attempt_id=attempt.id,
            question_id=q2.id,
            defaults={
                "written_answer": "I wake up at 7 o'clock. I brush my teeth and eat breakfast. Then I go to school. In the afternoon I do my homework. In the evening I read and go to bed.",
                "is_correct": True,
                "points_earned": 9,
                "ai_feedback_for_teacher": "Përgjigje e qartë dhe e përshtatshme për nivelin e klasës.",
                "ai_confidence": 0.88,
                "graded_by": "ai",
            },
        )
        answer2.is_correct = True
        answer2.points_earned = 9
        answer2.graded_by = "ai"

        analysis = first_or_create(
            db,
            AiSessionAnalysis,
            session_id=session.id,
            defaults={
                "teacher_id": teacher.id,
                "analysis_text": (
                    "Klasa ka performancë të mirë në fjalor, por disa nxënës kanë nevojë "
                    "për ushtrime shtesë në shkrimin e paragrafëve. Rekomandohen aktivitete "
                    "të shkurtra të përditshme për rutinën ditore dhe kontroll të strukturës së fjalisë."
                ),
                "model_name": "demo",
            },
        )
        analysis.teacher_id = teacher.id

        db.commit()
        print("Demo data ready.")
        print("Teacher: demo@schoolbridge.local")
        print("Password: Demo12345!")
        print("Online session code: DEMO24")
    finally:
        db.close()


if __name__ == "__main__":
    seed()
