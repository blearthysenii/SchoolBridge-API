import json
from dataclasses import dataclass

import httpx
from fastapi import HTTPException

from app.core.config import settings
from app.models.question import Question
from app.services.ai_feedback_language import ensure_ai_feedback_in_albanian


TEXT_QUESTION_TYPES = {"short_answer", "essay"}


@dataclass
class AiGrade:
    is_correct: bool
    points_earned: int
    confidence: float
    feedback: str


@dataclass
class AiGradingContext:
    grade: int | None = None
    classroom_name: str | None = None
    subject: str | None = None
    concept: str | None = None


def is_text_question(question: Question) -> bool:
    return question.question_type in TEXT_QUESTION_TYPES


def _clamp_grade(raw: dict, max_points: int) -> AiGrade:
    try:
        points_earned = int(round(float(raw.get("points_earned", 0))))
    except (TypeError, ValueError):
        points_earned = 0
    points_earned = max(0, min(points_earned, max_points))

    try:
        confidence = float(raw.get("confidence", 0))
    except (TypeError, ValueError):
        confidence = 0
    confidence = max(0, min(confidence, 1))

    is_correct = raw.get("is_correct")
    if not isinstance(is_correct, bool):
        is_correct = points_earned > 0

    feedback = raw.get("feedback")
    if not isinstance(feedback, str) or not feedback.strip():
        feedback = "Nuk u kthye shpjegim nga AI."

    return AiGrade(
        is_correct=is_correct,
        points_earned=points_earned,
        confidence=confidence,
        feedback=feedback.strip(),
    )


def grade_text_answer_with_ai(
    question: Question,
    student_answer: str | None,
    context: AiGradingContext | None = None,
) -> AiGrade:
    if not is_text_question(question):
        raise ValueError("AI grading is only allowed for text-based questions")

    if not student_answer or not student_answer.strip():
        return AiGrade(
            is_correct=False,
            points_earned=0,
            confidence=1.0,
            feedback="Nxënësi nuk ka dhënë përgjigje.",
        )

    if not settings.OPENAI_API_KEY:
        raise HTTPException(
            status_code=503,
            detail="OPENAI_API_KEY mungon ne konfigurimin e backend-it.",
        )

    context = context or AiGradingContext()
    grading_payload = {
        "grade": context.grade,
        "classroom": context.classroom_name,
        "subject": context.subject,
        "concept": context.concept,
        "question_type": question.question_type,
        "question": question.question_text,
        "expected_answer": question.expected_answer,
        "student_answer": student_answer.strip(),
        "max_points": question.points,
    }

    messages = [
        {
            "role": "system",
            "content": (
                "Ti je një mësimdhënës me përvojë që vlerëson vetëm këtë përgjigje tekstuale të nxënësit. "
                "Vlerëso sipas nivelit shkollor të dhënë në JSON. "
                "Përgjigjja e një nxënësi të klasës së parë duhet të gjykohet me pritshmëri shumë më të ulëta "
                "për gjuhën dhe plotësinë sesa përgjigjja e një nxënësi në klasë më të lartë. "
                "Përdor lëndën, temën, llojin e pyetjes, pyetjen, përgjigjen e pritur opsionale, "
                "përgjigjen e nxënësit dhe pikët maksimale. "
                "Mos e përkthe pyetjen, përgjigjen e pritur ose përgjigjen e nxënësit; trajtoji saktësisht siç janë shkruar. "
                "Vlerëso nëse përgjigjja i përgjigjet realisht pyetjes dhe analizo kuptimin, gramatikën, drejtshkrimin, "
                "fjalorin, strukturën e fjalisë, relevancën dhe plotësinë. "
                "Nëse ekziston përgjigje e pritur, përdore si kriter të mësimdhënësit, por prano edhe formulime të barasvlershme. "
                "Nëse nuk ekziston përgjigje e pritur, vlerëso sipas pyetjes dhe kontekstit të klasës. "
                "Jep pikë të pjesshme kur është e përshtatshme. "
                "Kthe VETËM JSON strikt, pa Markdown dhe pa tekst shtesë. "
                "JSON duhet të përmbajë: is_correct si boolean, points_earned si numër, "
                "max_points si numër, confidence si numër nga 0 deri në 1 dhe feedback si tekst për mësimdhënësin. "
                "Fusha feedback duhet të jetë gjithmonë vetëm në gjuhën shqipe, me shqipe të qartë, profesionale dhe të kuptueshme. "
                "Në feedback mos përkthe pyetjen ose përgjigjen e nxënësit; nëse i referohesh, ruaji siç janë shkruar. "
                "Mos jep më shumë pikë se max_points."
            ),
        },
        {
            "role": "user",
            "content": json.dumps(grading_payload, ensure_ascii=False),
        },
    ]

    try:
        response = httpx.post(
            "https://api.openai.com/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {settings.OPENAI_API_KEY}",
                "Content-Type": "application/json",
            },
            json={
                "model": settings.AI_MODEL,
                "messages": messages,
                "temperature": 0,
                "max_tokens": 300,
                "response_format": {"type": "json_object"},
            },
            timeout=60,
        )
    except httpx.RequestError:
        raise HTTPException(
            status_code=502,
            detail="Nuk u lidh dot me OpenAI per vleresimin e pergjigjes.",
        )

    if response.status_code >= 400:
        raise HTTPException(
            status_code=502,
            detail="OpenAI nuk e vleresoi dot pergjigjen. Kontrolloni konfigurimin ose provoni perseri.",
        )

    content = (
        response.json()
        .get("choices", [{}])[0]
        .get("message", {})
        .get("content")
    )
    if not isinstance(content, str) or not content.strip():
        raise HTTPException(
            status_code=502,
            detail="OpenAI ktheu pergjigje bosh per vleresimin.",
        )

    try:
        parsed = json.loads(content)
    except json.JSONDecodeError:
        raise HTTPException(
            status_code=502,
            detail="OpenAI nuk ktheu JSON te vlefshem per vleresimin.",
        )

    grade = _clamp_grade(parsed, question.points)
    grade.feedback = ensure_ai_feedback_in_albanian(
        grade.feedback,
        grading_payload,
        is_correct=grade.is_correct,
        points_earned=grade.points_earned,
        max_points=question.points,
    )
    return grade
