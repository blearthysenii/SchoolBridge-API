from datetime import datetime, timezone

from fastapi import HTTPException
from jose import jwt

from app.core.config import settings
from app.models.classroom import Classroom
from app.models.concept import Concept
from app.models.question import Question
from app.models.question_option import QuestionOption
from app.models.result import Result
from app.models.student import Student
from app.models.student_answer import StudentAnswer
from app.models.subject import Subject
from app.models.test import Test as SchoolTest
from app.models.test_session import TestSession as OnlineTestSession
from app.models.user import User
from app.utils.security import create_access_token, hash_password


def now_naive():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def auth_headers(user: User) -> dict[str, str]:
    token = create_access_token(
        {"user_id": user.id, "email": user.email, "role": user.role}
    )
    return {"Authorization": f"Bearer {token}"}


def create_teacher(db_session, email: str = "teacher@example.com") -> User:
    teacher = User(
        full_name="Demo Teacher",
        email=email,
        password=hash_password("Password123"),
        role="teacher",
        is_verified=True,
    )
    db_session.add(teacher)
    db_session.commit()
    db_session.refresh(teacher)
    return teacher


def seed_course(db_session, teacher: User, suffix: str = ""):
    classroom = Classroom(
        name=f"Klasa Demo {suffix}".strip(),
        grade=1,
        description="Klase testuese",
        start_month="Shtator",
        start_year=2025,
        end_month="Qershor",
        end_year=2026,
        teacher_id=teacher.id,
    )
    db_session.add(classroom)
    db_session.flush()

    subject = Subject(name=f"Anglisht {suffix}".strip(), classroom_id=classroom.id)
    db_session.add(subject)
    db_session.flush()

    concept = Concept(name=f"Fjalor {suffix}".strip(), subject_id=subject.id)
    db_session.add(concept)
    db_session.flush()

    test = SchoolTest(
        title=f"Test Online {suffix}".strip(),
        classroom_id=classroom.id,
        subject_id=subject.id,
        status="published",
    )
    db_session.add(test)
    db_session.commit()
    db_session.refresh(classroom)
    db_session.refresh(subject)
    db_session.refresh(concept)
    db_session.refresh(test)
    return classroom, subject, concept, test


def test_login_remember_me_returns_longer_lived_token(client, db_session):
    teacher = create_teacher(db_session)

    response = client.post(
        "/users/login",
        json={
            "email": teacher.email,
            "password": "Password123",
            "remember_me": True,
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["remember_me"] is True
    assert body["expires_in"] == settings.REMEMBER_ME_ACCESS_TOKEN_EXPIRE_DAYS * 24 * 60 * 60

    decoded = jwt.decode(
        body["access_token"],
        settings.SECRET_KEY,
        algorithms=[settings.ALGORITHM],
    )
    assert decoded["email"] == teacher.email


def test_google_login_verifies_google_identity_instead_of_trusting_frontend_email(
    client,
    db_session,
    monkeypatch,
):
    real_user = create_teacher(db_session, "real-google@example.com")

    class GoogleUserInfoResponse:
        status_code = 200

        @staticmethod
        def json():
            return {
                "email": real_user.email,
                "name": real_user.full_name,
                "email_verified": True,
            }

    def fake_google_userinfo(*_args, **_kwargs):
        return GoogleUserInfoResponse()

    monkeypatch.setattr("app.routes.users.httpx.get", fake_google_userinfo)

    response = client.post(
        "/users/google-login",
        json={
            "credential": "valid-google-access-token",
            "remember_me": True,
            "user_info": {
                "email": "attacker@example.com",
                "name": "Attacker",
                "email_verified": True,
            },
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "existing_user"

    decoded = jwt.decode(
        body["access_token"],
        settings.SECRET_KEY,
        algorithms=[settings.ALGORITHM],
    )
    assert decoded["email"] == real_user.email


def test_question_creation_rejects_concept_outside_teacher_test_subject(client, db_session):
    teacher = create_teacher(db_session, "owner@example.com")
    other_teacher = create_teacher(db_session, "other@example.com")
    _classroom, _subject, allowed_concept, test = seed_course(db_session, teacher, "A")
    _other_classroom, _other_subject, forbidden_concept, _other_test = seed_course(
        db_session,
        other_teacher,
        "B",
    )

    payload = {
        "question_text": "Zgjidh pergjigjen e sakte.",
        "test_id": test.id,
        "concept_id": forbidden_concept.id,
        "question_type": "multiple_choice",
        "layout_position": "full",
        "points": 1,
        "options": [
            {"option_text": "A", "is_correct": True},
            {"option_text": "B", "is_correct": False},
        ],
    }

    rejected = client.post("/questions/", json=payload, headers=auth_headers(teacher))
    assert rejected.status_code == 404

    payload["concept_id"] = allowed_concept.id
    accepted = client.post("/questions/", json=payload, headers=auth_headers(teacher))
    assert accepted.status_code == 201


def test_online_submit_autosaves_ai_fallback_and_updates_analytics(
    client,
    db_session,
    monkeypatch,
):
    teacher = create_teacher(db_session, "online@example.com")
    classroom, _subject, concept, test = seed_course(db_session, teacher, "Online")

    student = Student(
        full_name="Arta Krasniqi",
        student_code="ARTA001",
        personal_number="PN-001",
        classroom_id=classroom.id,
    )
    db_session.add(student)
    db_session.flush()

    multiple_choice = Question(
        question_text="Cila fjale pershkruan nje person te qete?",
        question_type="multiple_choice",
        test_id=test.id,
        concept_id=concept.id,
        points=1,
    )
    short_answer = Question(
        question_text="Which word describes a reserved person?",
        question_type="short_answer",
        expected_answer="Introvert",
        test_id=test.id,
        concept_id=concept.id,
        points=1,
    )
    db_session.add_all([multiple_choice, short_answer])
    db_session.flush()

    correct_option = QuestionOption(
        question_id=multiple_choice.id,
        option_text="Introvert",
        is_correct=True,
    )
    wrong_option = QuestionOption(
        question_id=multiple_choice.id,
        option_text="Extrovert",
        is_correct=False,
    )
    session = OnlineTestSession(
        test_id=test.id,
        classroom_id=classroom.id,
        teacher_id=teacher.id,
        session_code="ABC123",
        status="active",
        started_at=now_naive(),
    )
    db_session.add_all([correct_option, wrong_option, session])
    db_session.commit()

    join_response = client.post(
        "/online-tests/join",
        json={"session_code": session.session_code, "student_code": student.student_code},
    )
    assert join_response.status_code == 200
    attempt_id = join_response.json()["attempt_id"]

    autosave_response = client.patch(
        f"/online-tests/attempt/{attempt_id}/answers",
        json={
            "question_id": short_answer.id,
            "written_answer": "Introvert",
        },
    )
    assert autosave_response.status_code == 200
    assert autosave_response.json()["saved_answers"][0]["written_answer"] == "Introvert"

    def failing_ai_grade(*_args, **_kwargs):
        raise HTTPException(status_code=502, detail="OpenAI timeout")

    monkeypatch.setattr(
        "app.routes.online_tests.grade_text_answer_with_ai",
        failing_ai_grade,
    )

    submit_response = client.post(
        f"/online-tests/attempt/{attempt_id}/submit",
        json={
            "answers": [
                {
                    "question_id": multiple_choice.id,
                    "selected_option_id": correct_option.id,
                }
            ]
        },
    )
    assert submit_response.status_code == 200

    db_session.expire_all()
    answers = db_session.query(StudentAnswer).filter(
        StudentAnswer.attempt_id == attempt_id,
    ).order_by(StudentAnswer.question_id).all()
    assert len(answers) == 2

    option_answer = next(answer for answer in answers if answer.question_id == multiple_choice.id)
    text_answer = next(answer for answer in answers if answer.question_id == short_answer.id)

    assert option_answer.is_correct is True
    assert option_answer.points_earned == 1
    assert option_answer.graded_by == "system"

    assert text_answer.is_correct is None
    assert text_answer.points_earned == 0
    assert text_answer.needs_teacher_review is True
    assert text_answer.graded_by == "system"

    synced_results = db_session.query(Result).filter(Result.student_id == student.id).all()
    assert len(synced_results) == 1
    assert synced_results[0].question_id == multiple_choice.id
    assert synced_results[0].is_correct is True

    analytics_response = client.get(
        f"/analytics/student/{student.id}",
        headers=auth_headers(teacher),
    )
    assert analytics_response.status_code == 200
    analytics = analytics_response.json()
    assert analytics["total_results"] == 1
    assert analytics["correct"] == 1
    assert analytics["success_rate"] == 100
