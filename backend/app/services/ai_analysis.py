import json
from datetime import datetime, timezone

import httpx
from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.ai_session_analysis import AiSessionAnalysis
from app.models.classroom import Classroom
from app.models.concept import Concept
from app.models.question import Question
from app.models.student import Student
from app.models.student_answer import StudentAnswer
from app.models.student_attempt import StudentAttempt
from app.models.test import Test
from app.models.test_session import TestSession


def utcnow_naive():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _rate(points_earned: int, max_points: int) -> int:
    if not max_points:
        return 0
    return round((points_earned / max_points) * 100)


def _effective_answer_points(answer: StudentAnswer) -> int:
    if answer.graded_by == "teacher" and answer.teacher_points_override is not None:
        return answer.teacher_points_override
    return answer.points_earned


def build_session_ai_payload(session: TestSession, db: Session) -> dict:
    test = db.query(Test).filter(Test.id == session.test_id).first()
    classroom = db.query(Classroom).filter(Classroom.id == session.classroom_id).first()

    attempts = (
        db.query(StudentAttempt, Student)
        .join(Student, StudentAttempt.student_id == Student.id)
        .filter(
            StudentAttempt.session_id == session.id,
            StudentAttempt.status == "submitted",
        )
        .order_by(Student.full_name)
        .all()
    )

    if not attempts:
        raise HTTPException(
            status_code=400,
            detail="Nuk ka dorëzime për të analizuar me AI.",
        )

    submitted_attempt_ids = [attempt.id for attempt, _ in attempts]
    total_students = db.query(Student).filter(
        Student.classroom_id == session.classroom_id,
        Student.is_active == True,
    ).count()

    percentages = [
        attempt.percentage or 0
        for attempt, _ in attempts
        if attempt.percentage is not None
    ]
    average_score = round(sum(percentages) / len(percentages), 1) if percentages else 0
    highest_score = max(percentages) if percentages else 0
    lowest_score = min(percentages) if percentages else 0

    rows = (
        db.query(StudentAnswer, StudentAttempt, Student, Question, Concept)
        .join(StudentAttempt, StudentAnswer.attempt_id == StudentAttempt.id)
        .join(Student, StudentAttempt.student_id == Student.id)
        .join(Question, StudentAnswer.question_id == Question.id)
        .join(Concept, Question.concept_id == Concept.id)
        .filter(StudentAttempt.id.in_(submitted_attempt_ids))
        .all()
    )

    concept_totals: dict[int, dict] = {}
    question_totals: dict[int, dict] = {}
    student_concepts: dict[int, dict[int, dict]] = {}

    for answer, attempt, student, question, concept in rows:
        concept_bucket = concept_totals.setdefault(
            concept.id,
            {
                "concept_id": concept.id,
                "concept_name": concept.name,
                "correct": 0,
                "incorrect": 0,
                "ungraded": 0,
                "total": 0,
                "points_earned": 0,
                "max_points": 0,
            },
        )
        question_bucket = question_totals.setdefault(
            question.id,
            {
                "question_id": question.id,
                "question_text": question.question_text,
                "concept_id": concept.id,
                "concept_name": concept.name,
                "correct": 0,
                "incorrect": 0,
                "ungraded": 0,
                "total": 0,
            },
        )
        student_bucket = student_concepts.setdefault(student.id, {}).setdefault(
            concept.id,
            {
                "concept_id": concept.id,
                "concept_name": concept.name,
                "correct": 0,
                "incorrect": 0,
                "ungraded": 0,
                "total": 0,
                "points_earned": 0,
                "max_points": 0,
            },
        )

        earned_points = _effective_answer_points(answer)
        for bucket in (concept_bucket, student_bucket):
            bucket["total"] += 1
            bucket["points_earned"] += earned_points
            bucket["max_points"] += question.points
            if answer.is_correct is True:
                bucket["correct"] += 1
            elif answer.is_correct is False:
                bucket["incorrect"] += 1
            else:
                bucket["ungraded"] += 1

        question_bucket["total"] += 1
        if answer.is_correct is True:
            question_bucket["correct"] += 1
        elif answer.is_correct is False:
            question_bucket["incorrect"] += 1
        else:
            question_bucket["ungraded"] += 1

    concepts = []
    for stats in concept_totals.values():
        success_rate = _rate(stats["points_earned"], stats["max_points"])
        concepts.append(
            {
                **stats,
                "success_rate": success_rate,
                "is_gap": success_rate < 60,
            }
        )
    concepts.sort(key=lambda item: item["success_rate"])

    questions_most_incorrect = []
    for stats in question_totals.values():
        incorrect_rate = round((stats["incorrect"] / stats["total"]) * 100) if stats["total"] else 0
        questions_most_incorrect.append(
            {
                **stats,
                "incorrect_rate": incorrect_rate,
            }
        )
    questions_most_incorrect.sort(key=lambda item: (item["incorrect"], item["incorrect_rate"]), reverse=True)

    students = []
    for attempt, student in attempts:
        concept_stats = []
        for stats in student_concepts.get(student.id, {}).values():
            success_rate = _rate(stats["points_earned"], stats["max_points"])
            concept_stats.append(
                {
                    **stats,
                    "success_rate": success_rate,
                    "is_gap": success_rate < 60,
                }
            )
        concept_stats.sort(key=lambda item: item["success_rate"])
        students.append(
            {
                "student_id": student.id,
                "student_name": student.full_name,
                "student_code": student.student_code,
                "score": attempt.score,
                "max_score": attempt.max_score,
                "percentage": attempt.percentage,
                "concepts": concept_stats,
                "gaps": [item for item in concept_stats if item["is_gap"]],
            }
        )

    students.sort(key=lambda item: item["percentage"] if item["percentage"] is not None else -1, reverse=True)

    return {
        "test": {
            "id": test.id if test else session.test_id,
            "title": test.title if test else "",
        },
        "session": {
            "id": session.id,
            "code": session.session_code,
            "status": session.status,
        },
        "classroom": {
            "id": classroom.id if classroom else session.classroom_id,
            "name": classroom.name if classroom else "",
        },
        "summary": {
            "total_students": total_students,
            "submitted_students": len(attempts),
            "average_score": average_score,
            "highest_score": highest_score,
            "lowest_score": lowest_score,
        },
        "students": students,
        "concepts": concepts,
        "questions_most_frequently_incorrect": questions_most_incorrect[:10],
        "classroom_concept_gaps": [item for item in concepts if item["is_gap"]],
        "student_concept_gaps": [
            {
                "student_id": student["student_id"],
                "student_name": student["student_name"],
                "student_code": student["student_code"],
                "gaps": student["gaps"],
            }
            for student in students
            if student["gaps"]
        ],
    }


def build_ai_messages(payload: dict) -> list[dict[str, str]]:
    system_prompt = (
        "Ti je analist pedagogjik per platformen SchoolBridge. "
        "Pergjigju gjithmone vetem ne gjuhen shqipe, pavaresisht gjuhes se pyetjeve ose pergjigjeve te nxenesve. "
        "Te gjitha arsyetimet, komentet, rekomandimet, ushtrimet e sugjeruara dhe analiza duhet te jene ne shqip "
        "te qarte, profesionale dhe te kuptueshme per mesimdhenesin. "
        "Mos perktheni pyetjet ose pergjigjet e nxenesve kur i citoni; ruaji saktesisht siç jane shkruar. "
        "Mos llogarit nota, pike, perqindje ose renditje te reja; "
        "perdor vetem vlerat qe jane dhene ne JSON. "
        "Mos zbulo pergjigje te sakta dhe mos shkruaj per nxenesit sikur te dhena mungojne kur JSON i ka. "
        "Krijo raport praktik per mesimdhenesin me Markdown dhe me seksionet e kerkuara."
    )
    user_prompt = (
        "Kthe kete JSON te strukturuar ne nje raport cilesor per mesimdhenesin. "
        "Raporti duhet te jete plotesisht ne shqip; vetem pyetjet ose pergjigjet e nxenesve qe citohen nga JSON "
        "duhet te mbeten ne gjuhen dhe formen origjinale. "
        "Perdor keto tituj saktesisht:\n\n"
        "## Përmbledhje\n"
        "## Rezultati mesatar\n"
        "## Nxënësit me performancën më të mirë\n"
        "## Nxënësit që kanë nevojë për mbështetje\n"
        "## Konceptet problematike\n"
        "## Analiza sipas koncepteve\n"
        "## Rekomandime për mësimdhënësin\n"
        "## Ushtrime të sugjeruara\n"
        "## Plani i orës së ardhshme\n\n"
        "Shkruaj shkurt, qarte dhe me hapa konkrete. "
        "Te dhenat jane:\n"
        f"{json.dumps(payload, ensure_ascii=False)}"
    )
    return [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]


def request_openai_analysis(payload: dict) -> str:
    if not settings.OPENAI_API_KEY:
        raise HTTPException(
            status_code=503,
            detail="OPENAI_API_KEY mungon ne konfigurimin e backend-it.",
        )

    messages = build_ai_messages(payload)
    request_body = {
        "model": settings.AI_MODEL,
        "messages": messages,
        "temperature": 0.3,
        "max_tokens": 1800,
    }

    try:
        response = httpx.post(
            "https://api.openai.com/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {settings.OPENAI_API_KEY}",
                "Content-Type": "application/json",
            },
            json=request_body,
            timeout=60,
        )
    except httpx.RequestError:
        raise HTTPException(
            status_code=502,
            detail="Nuk u lidh dot me OpenAI. Provoni perseri me vone.",
        )

    if response.status_code >= 400:
        raise HTTPException(
            status_code=502,
            detail="OpenAI nuk e gjeneroi analizen. Kontrolloni konfigurimin ose provoni perseri.",
        )

    data = response.json()
    content = (
        data.get("choices", [{}])[0]
        .get("message", {})
        .get("content")
    )
    if not isinstance(content, str) or not content.strip():
        raise HTTPException(
            status_code=502,
            detail="OpenAI ktheu pergjigje bosh per analizen.",
        )

    return content.strip()


def get_or_generate_ai_analysis(
    session: TestSession,
    db: Session,
    force: bool = False,
) -> AiSessionAnalysis:
    existing = db.query(AiSessionAnalysis).filter(
        AiSessionAnalysis.session_id == session.id,
    ).first()

    if existing and not force:
        return existing

    payload = build_session_ai_payload(session, db)
    analysis_text = request_openai_analysis(payload)
    now = utcnow_naive()

    if existing:
        existing.analysis_text = analysis_text
        existing.model_name = settings.AI_MODEL
        existing.updated_at = now
        db.commit()
        db.refresh(existing)
        return existing

    analysis = AiSessionAnalysis(
        session_id=session.id,
        teacher_id=session.teacher_id,
        analysis_text=analysis_text,
        model_name=settings.AI_MODEL,
        created_at=now,
        updated_at=now,
    )
    db.add(analysis)
    db.commit()
    db.refresh(analysis)
    return analysis
