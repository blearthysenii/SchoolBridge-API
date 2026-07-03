import json
from dataclasses import dataclass

import httpx
from fastapi import HTTPException

from app.core.config import settings
from app.models.question import Question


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
            feedback="No answer provided.",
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
                "You are an experienced teacher grading ONLY this text-based student answer. "
                "Grade at the school level provided in the JSON. "
                "A Grade 1 answer must be judged with much lower language and completeness "
                "expectations than a higher-grade answer. "
                "Use the subject, concept, question type, question, optional expected answer, "
                "student answer, and max points. "
                "Evaluate whether the answer actually answers the question, and assess meaning, "
                "grammar, spelling, vocabulary, sentence structure, relevance, and completeness. "
                "If an expected answer is provided, use it as the teacher rubric, but still allow "
                "equivalent correct wording. If no expected answer is provided, grade from the "
                "question and classroom context. "
                "Award partial credit when appropriate. "
                "Return STRICT JSON ONLY, with no markdown and no extra text. "
                "The JSON must contain: is_correct boolean, points_earned number, "
                "max_points number, confidence number from 0 to 1, feedback string for the teacher. "
                "Do not award more than max_points."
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

    return _clamp_grade(parsed, question.points)
