from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.question import Question
from app.models.question_option import QuestionOption
from app.models.student import Student
from app.models.student_answer import StudentAnswer
from app.models.student_attempt import StudentAttempt
from app.models.test import Test
from app.models.test_session import TestSession
from app.schemas.online_test import (
    PublicAttemptResponse,
    PublicJoinRequest,
    PublicQuestion,
    PublicQuestionOption,
    PublicSubmitRequest,
    PublicSubmitResponse,
)
from app.services.ai_grading import grade_text_answer_with_ai, is_text_question

router = APIRouter(prefix="/online-tests", tags=["Testet online"])


def utcnow_naive() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def load_public_questions(test_id: int, db: Session) -> list[dict]:
    questions = db.query(Question).filter(
        Question.test_id == test_id,
    ).order_by(Question.id).all()

    if not questions:
        return []

    options = (
        db.query(QuestionOption)
        .filter(QuestionOption.question_id.in_([question.id for question in questions]))
        .order_by(QuestionOption.question_id, QuestionOption.id)
        .all()
    )
    options_by_question: dict[int, list[QuestionOption]] = {}
    for option in options:
        options_by_question.setdefault(option.question_id, []).append(option)

    return [
        {
            "id": question.id,
            "question_text": question.question_text,
            "question_type": question.question_type,
            "points": question.points,
            "options": [
                {
                    "id": option.id,
                    "option_text": option.option_text,
                }
                for option in options_by_question.get(question.id, [])
            ],
        }
        for question in questions
    ]


def public_attempt_payload(attempt: StudentAttempt, db: Session) -> dict:
    session = db.query(TestSession).filter(TestSession.id == attempt.session_id).first()
    test = db.query(Test).filter(Test.id == attempt.test_id).first()
    questions = [] if attempt.status == "submitted" else load_public_questions(attempt.test_id, db)

    return {
        "attempt_id": attempt.id,
        "session_id": attempt.session_id,
        "session_code": session.session_code if session else "",
        "session_status": session.status if session else "ended",
        "attempt_status": attempt.status,
        "test_id": attempt.test_id,
        "test_title": test.title if test else "",
        "questions": questions,
    }


@router.post("/join", response_model=PublicAttemptResponse)
def join_online_test(
    join_data: PublicJoinRequest,
    db: Session = Depends(get_db),
):
    session = db.query(TestSession).filter(
        TestSession.session_code == join_data.session_code.upper(),
    ).first()
    if not session:
        raise HTTPException(status_code=404, detail="Seanca nuk u gjet")
    if session.status == "ended":
        raise HTTPException(status_code=400, detail="Seanca ka perfunduar")

    student = db.query(Student).filter(
        Student.student_code == join_data.student_code,
        Student.is_active == True,
    ).first()
    if not student:
        raise HTTPException(status_code=404, detail="Kodi i nxenesit nuk u gjet")
    if student.classroom_id != session.classroom_id:
        raise HTTPException(status_code=403, detail="Nxenesi nuk i perket kesaj klase")

    attempt = db.query(StudentAttempt).filter(
        StudentAttempt.session_id == session.id,
        StudentAttempt.student_id == student.id,
    ).first()

    if attempt and attempt.status == "submitted":
        raise HTTPException(status_code=400, detail="Ky test eshte dorezuar tashme")

    now = utcnow_naive()
    if not attempt:
        attempt = StudentAttempt(
            session_id=session.id,
            test_id=session.test_id,
            student_id=student.id,
            status="in_progress" if session.status == "active" else "joined",
            started_at=now if session.status == "active" else None,
            created_at=now,
        )
        db.add(attempt)
        db.commit()
        db.refresh(attempt)
    elif session.status == "active" and attempt.status == "joined":
        attempt.status = "in_progress"
        if attempt.started_at is None:
            attempt.started_at = now
        db.commit()
        db.refresh(attempt)

    return public_attempt_payload(attempt, db)


@router.get("/attempt/{attempt_id}", response_model=PublicAttemptResponse)
def get_online_attempt(
    attempt_id: int,
    db: Session = Depends(get_db),
):
    attempt = db.query(StudentAttempt).filter(StudentAttempt.id == attempt_id).first()
    if not attempt:
        raise HTTPException(status_code=404, detail="Tentimi nuk u gjet")

    session = db.query(TestSession).filter(TestSession.id == attempt.session_id).first()
    if session and session.status == "active" and attempt.status == "joined":
        attempt.status = "in_progress"
        if attempt.started_at is None:
            attempt.started_at = utcnow_naive()
        db.commit()
        db.refresh(attempt)

    return public_attempt_payload(attempt, db)


@router.post("/attempt/{attempt_id}/submit", response_model=PublicSubmitResponse)
def submit_online_attempt(
    attempt_id: int,
    submit_data: PublicSubmitRequest,
    db: Session = Depends(get_db),
):
    attempt = db.query(StudentAttempt).filter(StudentAttempt.id == attempt_id).first()
    if not attempt:
        raise HTTPException(status_code=404, detail="Tentimi nuk u gjet")
    if attempt.status == "submitted":
        return {"message": "Testi u dor\u00ebzua me sukses."}

    session = db.query(TestSession).filter(TestSession.id == attempt.session_id).first()
    if not session or session.status == "ended":
        raise HTTPException(status_code=400, detail="Testi eshte mbyllur")
    if session.status == "waiting":
        raise HTTPException(status_code=400, detail="Testi nuk ka filluar ende")
    if session.status == "paused":
        raise HTTPException(status_code=400, detail="Testi eshte pauzuar")

    existing_answer = db.query(StudentAnswer.id).filter(
        StudentAnswer.attempt_id == attempt.id,
    ).first()
    if existing_answer:
        raise HTTPException(status_code=400, detail="Pergjigjet jane ruajtur tashme")

    questions = db.query(Question).filter(
        Question.test_id == attempt.test_id,
    ).order_by(Question.id).all()
    question_map = {question.id: question for question in questions}

    submitted_question_ids = [answer.question_id for answer in submit_data.answers]
    if len(submitted_question_ids) != len(set(submitted_question_ids)):
        raise HTTPException(status_code=400, detail="Ka pyetje te perseritura ne dorezim")

    invalid_question_ids = set(submitted_question_ids) - set(question_map.keys())
    if invalid_question_ids:
        raise HTTPException(
            status_code=400,
            detail=f"Pyetjet nuk u gjeten ne kete test: {sorted(invalid_question_ids)}",
        )

    answers_by_question = {answer.question_id: answer for answer in submit_data.answers}
    all_options = db.query(QuestionOption).filter(
        QuestionOption.question_id.in_(list(question_map.keys())),
    ).all()
    options_by_id = {option.id: option for option in all_options}

    score = 0
    max_score = sum(question.points for question in questions)
    answer_records: list[StudentAnswer] = []

    for question in questions:
        submitted = answers_by_question.get(question.id)
        selected_option_id = submitted.selected_option_id if submitted else None
        written_answer = submitted.written_answer.strip() if submitted and submitted.written_answer else None
        is_correct = None
        points_earned = 0
        ai_feedback_for_teacher = None
        ai_confidence = None
        graded_by = "system"

        if question.question_type in ["multiple_choice", "true_false"]:
            if selected_option_id is not None:
                option = options_by_id.get(selected_option_id)
                if not option or option.question_id != question.id:
                    raise HTTPException(status_code=400, detail="Opsioni i zgjedhur nuk i perket pyetjes")
                is_correct = option.is_correct
                if option.is_correct:
                    points_earned = question.points
            else:
                is_correct = False
        elif is_text_question(question):
            ai_grade = grade_text_answer_with_ai(question, written_answer)
            is_correct = ai_grade.is_correct
            points_earned = ai_grade.points_earned
            ai_feedback_for_teacher = ai_grade.feedback
            ai_confidence = ai_grade.confidence
            graded_by = "ai"

        score += points_earned
        answer_records.append(
            StudentAnswer(
                attempt_id=attempt.id,
                question_id=question.id,
                selected_option_id=selected_option_id,
                written_answer=written_answer,
                is_correct=is_correct,
                points_earned=points_earned,
                ai_feedback_for_teacher=ai_feedback_for_teacher,
                ai_confidence=ai_confidence,
                graded_by=graded_by,
                created_at=utcnow_naive(),
            )
        )

    attempt.status = "submitted"
    attempt.score = score
    attempt.max_score = max_score
    attempt.percentage = round((score / max_score) * 100, 2) if max_score else 0
    attempt.submitted_at = utcnow_naive()

    db.add_all(answer_records)
    db.commit()
    return {"message": "Testi u dor\u00ebzua me sukses."}
