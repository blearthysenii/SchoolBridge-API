from datetime import datetime, timezone
from io import BytesIO
import random
from xml.sax.saxutils import escape
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.ai_session_analysis import AiSessionAnalysis
from app.models.classroom import Classroom
from app.models.concept import Concept
from app.models.question import Question
from app.models.question_option import QuestionOption
from app.models.student import Student
from app.models.student_answer import StudentAnswer
from app.models.student_attempt import StudentAttempt
from app.models.test import Test
from app.models.test_session import TestSession
from app.models.user import User
from app.schemas.ai_analysis import AiSessionAnalysisResponse
from app.schemas.online_test import (
    SessionClassroomConceptStat,
    SessionStudentAnalytics,
    SessionStudentConceptStat,
    TeacherAnswerOverrideRequest,
    StudentAttemptSummary,
    TeacherAnswerResult,
    TeacherAttemptResult,
    TestSessionAnalyticsResponse,
    TestSessionCreate,
    TestSessionDetailResponse,
    TestSessionResponse,
    TestSessionResultsResponse,
)
from app.services.ai_analysis import get_or_generate_ai_analysis
from app.services.ai_feedback_language import normalize_ai_feedback_for_display
from app.services.student_statistics import calculate_student_statistics, sync_online_attempt_to_results
from app.utils.security import require_teacher

router = APIRouter(prefix="/test-sessions", tags=["Seancat online"])

_SESSION_RANDOM = random.SystemRandom()
_SESSION_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
KOSOVO_TIME_ZONE = ZoneInfo("Europe/Belgrade")


def utcnow_naive() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def to_kosovo_datetime(value: datetime) -> datetime:
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(KOSOVO_TIME_ZONE)


def generate_session_code(db: Session) -> str:
    for _ in range(100):
        code = "".join(_SESSION_RANDOM.choice(_SESSION_ALPHABET) for _ in range(6))
        exists = db.query(TestSession.id).filter(TestSession.session_code == code).first()
        if not exists:
            return code
    raise HTTPException(status_code=500, detail="Nuk u gjenerua dot kodi i seances")


def get_teacher_session(session_id: int, db: Session, current_user: User) -> TestSession:
    session = db.query(TestSession).filter(
        TestSession.id == session_id,
        TestSession.teacher_id == current_user.id,
    ).first()
    if not session:
        raise HTTPException(status_code=404, detail="Seanca nuk u gjet")
    return session


def get_teacher_session_by_code(session_code: str, db: Session, current_user: User) -> TestSession:
    session = db.query(TestSession).filter(
        TestSession.session_code == session_code.strip().upper(),
        TestSession.teacher_id == current_user.id,
    ).first()
    if not session:
        raise HTTPException(status_code=404, detail="Seanca nuk u gjet")
    return session


def attempt_summary(attempt: StudentAttempt, student: Student) -> dict:
    return {
        "attempt_id": attempt.id,
        "student_id": student.id,
        "student_name": student.full_name,
        "student_code": student.student_code,
        "status": attempt.status,
        "score": attempt.score,
        "max_score": attempt.max_score,
        "percentage": attempt.percentage,
        "started_at": attempt.started_at,
        "submitted_at": attempt.submitted_at,
        "created_at": attempt.created_at,
    }


def effective_answer_points(answer: StudentAnswer) -> int:
    if answer.graded_by == "teacher" and answer.teacher_points_override is not None:
        return answer.teacher_points_override
    return answer.points_earned


def effective_answer_feedback(answer: StudentAnswer) -> str | None:
    if answer.graded_by == "teacher" and answer.teacher_feedback_override is not None:
        return answer.teacher_feedback_override
    return normalize_ai_feedback_for_display(
        answer.ai_feedback_for_teacher,
        is_correct=answer.is_correct,
        points_earned=effective_answer_points(answer),
        max_points=answer.question.points if answer.question else None,
    )


def teacher_answer_payload(
    answer: StudentAnswer,
    question: Question,
    concept: Concept,
    option: QuestionOption | None,
) -> dict:
    effective_points = effective_answer_points(answer)
    ai_feedback = normalize_ai_feedback_for_display(
        answer.ai_feedback_for_teacher,
        is_correct=answer.is_correct,
        points_earned=effective_points,
        max_points=question.points,
    )
    return {
        "answer_id": answer.id,
        "question_id": question.id,
        "question_text": question.question_text,
        "concept_id": concept.id,
        "concept_name": concept.name,
        "expected_answer": question.expected_answer,
        "selected_option_id": answer.selected_option_id,
        "selected_option_text": option.option_text if option else None,
        "written_answer": answer.written_answer,
        "is_correct": answer.is_correct,
        "ai_points_earned": answer.points_earned,
        "points_earned": effective_points,
        "max_points": question.points,
        "ai_feedback_for_teacher": ai_feedback,
        "ai_confidence": answer.ai_confidence,
        "needs_teacher_review": answer.needs_teacher_review,
        "teacher_points_override": answer.teacher_points_override,
        "teacher_feedback_override": answer.teacher_feedback_override,
        "feedback_for_teacher": effective_answer_feedback(answer),
        "graded_by": answer.graded_by,
    }


def recalculate_attempt_score(attempt: StudentAttempt, db: Session) -> None:
    rows = (
        db.query(StudentAnswer, Question)
        .join(Question, StudentAnswer.question_id == Question.id)
        .filter(StudentAnswer.attempt_id == attempt.id)
        .all()
    )
    score = sum(effective_answer_points(answer) for answer, _question in rows)
    max_score = sum(question.points for _answer, question in rows)
    attempt.score = score
    attempt.max_score = max_score
    attempt.percentage = round((score / max_score) * 100, 2) if max_score else 0


def load_attempt_summaries(session_id: int, db: Session) -> list[dict]:
    rows = (
        db.query(StudentAttempt, Student)
        .join(Student, StudentAttempt.student_id == Student.id)
        .filter(StudentAttempt.session_id == session_id)
        .order_by(Student.full_name)
        .all()
    )
    return [attempt_summary(attempt, student) for attempt, student in rows]


def session_detail(session: TestSession, db: Session) -> dict:
    test = db.query(Test).filter(Test.id == session.test_id).first()
    classroom = db.query(Classroom).filter(Classroom.id == session.classroom_id).first()
    return {
        "id": session.id,
        "test_id": session.test_id,
        "classroom_id": session.classroom_id,
        "teacher_id": session.teacher_id,
        "session_code": session.session_code,
        "status": session.status,
        "started_at": session.started_at,
        "paused_at": session.paused_at,
        "resumed_at": session.resumed_at,
        "ended_at": session.ended_at,
        "created_at": session.created_at,
        "test_title": test.title if test else "",
        "classroom_name": classroom.name if classroom else "",
        "attempts": load_attempt_summaries(session.id, db),
    }


@router.post("/", response_model=TestSessionDetailResponse, status_code=201)
def create_test_session(
    session_data: TestSessionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher),
):
    test = (
        db.query(Test)
        .join(Classroom)
        .filter(
            Test.id == session_data.test_id,
            Classroom.teacher_id == current_user.id,
            Test.status != "archived",
        )
        .first()
    )
    if not test:
        raise HTTPException(status_code=404, detail="Testi nuk u gjet")

    has_questions = db.query(Question.id).filter(Question.test_id == test.id).first()
    if not has_questions:
        raise HTTPException(status_code=400, detail="Shtoni pyetje para publikimit online")

    session = TestSession(
        test_id=test.id,
        classroom_id=test.classroom_id,
        teacher_id=current_user.id,
        session_code=generate_session_code(db),
        status="waiting",
        created_at=utcnow_naive(),
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    return session_detail(session, db)


@router.get("/test/{test_id}", response_model=list[TestSessionDetailResponse])
def get_sessions_by_test(
    test_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher),
):
    test = (
        db.query(Test)
        .join(Classroom)
        .filter(
            Test.id == test_id,
            Classroom.teacher_id == current_user.id,
        )
        .first()
    )
    if not test:
        raise HTTPException(status_code=404, detail="Testi nuk u gjet")

    sessions = db.query(TestSession).filter(
        TestSession.test_id == test_id,
        TestSession.teacher_id == current_user.id,
    ).order_by(TestSession.created_at.desc()).all()
    return [session_detail(session, db) for session in sessions]


@router.get("/{session_id}/results", response_model=TestSessionResultsResponse)
def get_session_results(
    session_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher),
):
    session = get_teacher_session(session_id, db, current_user)
    base = session_detail(session, db)

    answer_rows = (
        db.query(StudentAnswer, StudentAttempt, Student, Question, Concept, QuestionOption)
        .join(StudentAttempt, StudentAnswer.attempt_id == StudentAttempt.id)
        .join(Student, StudentAttempt.student_id == Student.id)
        .join(Question, StudentAnswer.question_id == Question.id)
        .join(Concept, Question.concept_id == Concept.id)
        .outerjoin(QuestionOption, StudentAnswer.selected_option_id == QuestionOption.id)
        .filter(StudentAttempt.session_id == session.id)
        .order_by(Student.full_name, Question.id)
        .all()
    )

    attempts: dict[int, dict] = {}
    for answer, attempt, student, question, concept, option in answer_rows:
        if attempt.id not in attempts:
            attempts[attempt.id] = {
                **attempt_summary(attempt, student),
                "answers": [],
            }

        attempts[attempt.id]["answers"].append(
            teacher_answer_payload(answer, question, concept, option)
        )

    for summary in base["attempts"]:
        attempts.setdefault(summary["attempt_id"], {**summary, "answers": []})

    return {
        **{key: base[key] for key in TestSessionResponse.model_fields.keys()},
        "test_title": base["test_title"],
        "classroom_name": base["classroom_name"],
        "results": list(attempts.values()),
    }


@router.put("/{session_id}/answers/{answer_id}", response_model=TeacherAnswerResult)
def override_session_answer_grade(
    session_id: int,
    answer_id: int,
    override_data: TeacherAnswerOverrideRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher),
):
    session = get_teacher_session(session_id, db, current_user)
    row = (
        db.query(StudentAnswer, StudentAttempt, Question, Concept, QuestionOption)
        .join(StudentAttempt, StudentAnswer.attempt_id == StudentAttempt.id)
        .join(Question, StudentAnswer.question_id == Question.id)
        .join(Concept, Question.concept_id == Concept.id)
        .outerjoin(QuestionOption, StudentAnswer.selected_option_id == QuestionOption.id)
        .filter(
            StudentAnswer.id == answer_id,
            StudentAttempt.session_id == session.id,
        )
        .first()
    )
    if not row:
        raise HTTPException(status_code=404, detail="Pergjigjja nuk u gjet")

    answer, attempt, question, concept, option = row
    if override_data.points_earned < 0 or override_data.points_earned > question.points:
        raise HTTPException(
            status_code=400,
            detail=f"Piket duhet te jene midis 0 dhe {question.points}",
        )

    answer.teacher_points_override = override_data.points_earned
    answer.teacher_feedback_override = (
        override_data.feedback.strip()
        if override_data.feedback and override_data.feedback.strip()
        else None
    )
    answer.is_correct = (
        override_data.is_correct
        if override_data.is_correct is not None
        else override_data.points_earned > 0
    )
    answer.needs_teacher_review = False
    answer.graded_by = "teacher"
    recalculate_attempt_score(attempt, db)
    sync_online_attempt_to_results(attempt, db)
    calculate_student_statistics(attempt.student_id, db)
    db.query(AiSessionAnalysis).filter(
        AiSessionAnalysis.session_id == session.id,
    ).delete(synchronize_session=False)

    db.commit()
    db.refresh(answer)
    db.refresh(attempt)
    return teacher_answer_payload(answer, question, concept, option)


@router.get("/{session_id}/analytics", response_model=TestSessionAnalyticsResponse)
def get_session_analytics(
    session_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher),
):
    session = get_teacher_session(session_id, db, current_user)
    base = session_detail(session, db)
    attempts = load_attempt_summaries(session.id, db)
    submitted_attempt_ids = [
        attempt["attempt_id"]
        for attempt in attempts
        if attempt["status"] == "submitted"
    ]

    total_students = db.query(Student).filter(
        Student.classroom_id == session.classroom_id,
        Student.is_active == True,
    ).count()
    submitted = [attempt for attempt in attempts if attempt["status"] == "submitted"]
    average_score = (
        round(sum((attempt["percentage"] or 0) for attempt in submitted) / len(submitted), 1)
        if submitted
        else 0
    )

    if not submitted_attempt_ids:
        return {
            "session_id": session.id,
            "session_code": session.session_code,
            "status": session.status,
            "test_id": session.test_id,
            "test_title": base["test_title"],
            "classroom_id": session.classroom_id,
            "classroom_name": base["classroom_name"],
            "total_students": total_students,
            "joined_count": len(attempts),
            "submitted_count": 0,
            "average_score": 0,
            "student_results": attempts,
            "student_concept_stats": [],
            "concept_stats": [],
            "classroom_gaps": [],
        }

    rows = (
        db.query(StudentAnswer, StudentAttempt, Student, Question, Concept)
        .join(StudentAttempt, StudentAnswer.attempt_id == StudentAttempt.id)
        .join(Student, StudentAttempt.student_id == Student.id)
        .join(Question, StudentAnswer.question_id == Question.id)
        .join(Concept, Question.concept_id == Concept.id)
        .filter(StudentAttempt.id.in_(submitted_attempt_ids))
        .all()
    )

    student_concepts: dict[int, dict[int, dict]] = {}
    student_info: dict[int, dict] = {}
    concept_totals: dict[int, dict] = {}

    for answer, attempt, student, question, concept in rows:
        student_info[student.id] = {
            "student_id": student.id,
            "student_name": student.full_name,
            "student_code": student.student_code,
            "score": attempt.score,
            "max_score": attempt.max_score,
            "percentage": attempt.percentage,
            "status": attempt.status,
        }

        student_concepts.setdefault(student.id, {})
        if concept.id not in student_concepts[student.id]:
            student_concepts[student.id][concept.id] = {
                "concept_id": concept.id,
                "concept_name": concept.name,
                "correct": 0,
                "total": 0,
                "points_earned": 0,
                "max_points": 0,
            }
        if concept.id not in concept_totals:
            concept_totals[concept.id] = {
                "concept_id": concept.id,
                "concept_name": concept.name,
                "correct": 0,
                "total": 0,
                "points_earned": 0,
                "max_points": 0,
            }

        earned_points = effective_answer_points(answer)
        for bucket in (student_concepts[student.id][concept.id], concept_totals[concept.id]):
            bucket["total"] += 1
            bucket["points_earned"] += earned_points
            bucket["max_points"] += question.points
            if answer.is_correct:
                bucket["correct"] += 1

    def finalize_concept_stat(stats: dict) -> dict:
        success_rate = round((stats["points_earned"] / stats["max_points"]) * 100) if stats["max_points"] else 0
        return {
            **stats,
            "success_rate": success_rate,
            "is_gap": success_rate < 60,
        }

    student_concept_stats = []
    struggled_by_concept: dict[int, int] = {}
    for student_id, concepts in student_concepts.items():
        finalized = [finalize_concept_stat(stats) for stats in concepts.values()]
        for concept in finalized:
            if concept["is_gap"]:
                struggled_by_concept[concept["concept_id"]] = struggled_by_concept.get(concept["concept_id"], 0) + 1
        finalized.sort(key=lambda item: item["success_rate"])
        student_concept_stats.append(
            {
                **student_info[student_id],
                "concepts": finalized,
                "learning_gaps": [concept for concept in finalized if concept["is_gap"]],
            }
        )
    student_concept_stats.sort(key=lambda item: item["percentage"] if item["percentage"] is not None else -1)

    concept_stats = []
    students_total = len(submitted)
    for stats in concept_totals.values():
        finalized = finalize_concept_stat(stats)
        students_struggled = struggled_by_concept.get(finalized["concept_id"], 0)
        concept_stats.append(
            {
                **finalized,
                "students_struggled": students_struggled,
                "students_total": students_total,
                "struggled_percentage": round((students_struggled / students_total) * 100) if students_total else 0,
            }
        )
    concept_stats.sort(key=lambda item: (item["success_rate"], -item["students_struggled"]))

    return {
        "session_id": session.id,
        "session_code": session.session_code,
        "status": session.status,
        "test_id": session.test_id,
        "test_title": base["test_title"],
        "classroom_id": session.classroom_id,
        "classroom_name": base["classroom_name"],
        "total_students": total_students,
        "joined_count": len(attempts),
        "submitted_count": len(submitted),
        "average_score": average_score,
        "student_results": attempts,
        "student_concept_stats": student_concept_stats,
        "concept_stats": concept_stats,
        "classroom_gaps": [concept for concept in concept_stats if concept["is_gap"]],
    }


@router.post("/{session_id}/start", response_model=TestSessionDetailResponse)
def start_session(
    session_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher),
):
    session = get_teacher_session(session_id, db, current_user)
    if session.status == "ended":
        raise HTTPException(status_code=400, detail="Seanca ka perfunduar")
    if session.status == "paused":
        raise HTTPException(status_code=400, detail="Perdor Resume per te vazhduar seancen")

    now = utcnow_naive()
    session.status = "active"
    if session.started_at is None:
        session.started_at = now

    joined_attempts = db.query(StudentAttempt).filter(
        StudentAttempt.session_id == session.id,
        StudentAttempt.status == "joined",
    ).all()
    for attempt in joined_attempts:
        attempt.status = "in_progress"
        if attempt.started_at is None:
            attempt.started_at = now

    db.commit()
    db.refresh(session)
    return session_detail(session, db)


@router.post("/{session_id}/pause", response_model=TestSessionDetailResponse)
def pause_session(
    session_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher),
):
    session = get_teacher_session(session_id, db, current_user)
    if session.status != "active":
        raise HTTPException(status_code=400, detail="Vetem seanca aktive mund te pauzohet")

    session.status = "paused"
    session.paused_at = utcnow_naive()
    db.commit()
    db.refresh(session)
    return session_detail(session, db)


@router.post("/{session_id}/resume", response_model=TestSessionDetailResponse)
def resume_session(
    session_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher),
):
    session = get_teacher_session(session_id, db, current_user)
    if session.status != "paused":
        raise HTTPException(status_code=400, detail="Vetem seanca e pauzuar mund te vazhdohet")

    now = utcnow_naive()
    session.status = "active"
    session.resumed_at = now

    joined_attempts = db.query(StudentAttempt).filter(
        StudentAttempt.session_id == session.id,
        StudentAttempt.status == "joined",
    ).all()
    for attempt in joined_attempts:
        attempt.status = "in_progress"
        if attempt.started_at is None:
            attempt.started_at = now

    db.commit()
    db.refresh(session)
    return session_detail(session, db)


@router.post("/{session_id}/end", response_model=TestSessionDetailResponse)
def end_session(
    session_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher),
):
    session = get_teacher_session(session_id, db, current_user)
    if session.status != "ended":
        session.status = "ended"
        session.ended_at = utcnow_naive()
        db.commit()
        db.refresh(session)
    return session_detail(session, db)


@router.get("/{session_id}/ai-analysis", response_model=AiSessionAnalysisResponse)
def get_session_ai_analysis(
    session_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher),
):
    session = get_teacher_session(session_id, db, current_user)
    analysis = db.query(AiSessionAnalysis).filter(
        AiSessionAnalysis.session_id == session.id,
        AiSessionAnalysis.teacher_id == current_user.id,
    ).first()
    if not analysis:
        raise HTTPException(status_code=404, detail="Analiza nga AI nuk eshte gjeneruar ende")
    return analysis


@router.post("/{session_id}/ai-analysis", response_model=AiSessionAnalysisResponse)
def create_session_ai_analysis(
    session_id: int,
    force: bool = False,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher),
):
    session = get_teacher_session(session_id, db, current_user)
    return get_or_generate_ai_analysis(session, db, force=force)


@router.delete("/{session_id}/ai-analysis")
def delete_session_ai_analysis(
    session_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher),
):
    session = get_teacher_session(session_id, db, current_user)
    analysis = db.query(AiSessionAnalysis).filter(
        AiSessionAnalysis.session_id == session.id,
        AiSessionAnalysis.teacher_id == current_user.id,
    ).first()
    if not analysis:
        raise HTTPException(status_code=404, detail="Analiza nga AI nuk u gjet")

    db.delete(analysis)
    db.commit()
    return {"message": "Analiza nga AI u fshi me sukses"}


@router.get("/{session_id}/ai-analysis/pdf")
def download_session_ai_analysis_pdf(
    session_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher),
):
    session = get_teacher_session(session_id, db, current_user)
    analysis = db.query(AiSessionAnalysis).filter(
        AiSessionAnalysis.session_id == session.id,
        AiSessionAnalysis.teacher_id == current_user.id,
    ).first()
    if not analysis:
        raise HTTPException(status_code=404, detail="Analiza nga AI nuk eshte gjeneruar ende")

    test = db.query(Test).filter(Test.id == session.test_id).first()
    classroom = db.query(Classroom).filter(Classroom.id == session.classroom_id).first()

    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=18 * mm,
        leftMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
    )
    base_styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "AiReportTitle",
        parent=base_styles["Title"],
        alignment=TA_CENTER,
        fontName="Helvetica-Bold",
        fontSize=16,
        leading=20,
        spaceAfter=10,
    )
    meta_style = ParagraphStyle(
        "AiReportMeta",
        parent=base_styles["Normal"],
        fontName="Helvetica",
        fontSize=9,
        leading=12,
        textColor="#475569",
        spaceAfter=3,
    )
    body_style = ParagraphStyle(
        "AiReportBody",
        parent=base_styles["BodyText"],
        fontName="Helvetica",
        fontSize=10.5,
        leading=15,
        spaceAfter=6,
    )

    story = [
        Paragraph("Raporti i Analizës nga AI", title_style),
        Paragraph(f"Testi: {escape(test.title if test else '')}", meta_style),
        Paragraph(f"Klasa: {escape(classroom.name if classroom else '')}", meta_style),
        Paragraph(f"Seanca: {escape(session.session_code)}", meta_style),
        Paragraph(
            f"Modeli: {escape(analysis.model_name)} · Përditësuar: "
            f"{to_kosovo_datetime(analysis.updated_at).strftime('%d.%m.%Y %H:%M')}",
            meta_style,
        ),
        Spacer(1, 8),
    ]

    for line in analysis.analysis_text.splitlines():
        text = line.strip()
        if not text:
            story.append(Spacer(1, 6))
            continue
        story.append(Paragraph(escape(text), body_style))

    doc.build(story)
    buffer.seek(0)
    filename = f"schoolbridge-ai-analysis-{session.session_code}.pdf"
    return StreamingResponse(
        buffer,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/{session_code}", response_model=TestSessionDetailResponse)
def get_session_by_code(
    session_code: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher),
):
    session = get_teacher_session_by_code(session_code, db, current_user)
    return session_detail(session, db)
