import json
import re

import httpx

from app.core.config import settings


COMMON_FEEDBACK_TRANSLATIONS = {
    "the answer is correct and directly addresses the question": (
        "Përgjigjja është e saktë dhe i përgjigjet drejtpërdrejt pyetjes."
    ),
    "the answer is correct and directly addresses the question.": (
        "Përgjigjja është e saktë dhe i përgjigjet drejtpërdrejt pyetjes."
    ),
    "the answer is incorrect": "Përgjigjja është e pasaktë.",
    "the answer is partially correct": "Përgjigjja është pjesërisht e saktë.",
    "no answer provided": "Nxënësi nuk ka dhënë përgjigje.",
}

ENGLISH_MARKERS = {
    " the ",
    " answer ",
    " correct ",
    " incorrect ",
    " directly ",
    " addresses ",
    " question ",
    " student ",
    " response ",
    " grammar ",
    " spelling ",
    " vocabulary ",
    " complete ",
    " relevant ",
    " partially ",
    " because ",
}

ALBANIAN_MARKERS = {
    " përgjigj",
    " pyetjes",
    " nxënës",
    " nxenes",
    " sakt",
    " pasakt",
    " mësimdhënës",
    " mesimdhenes",
    " drejtshkrim",
    " gramatik",
    " fjalor",
    " plot",
    " sepse",
}


def _normalize_text(value: str) -> str:
    return re.sub(r"\s+", " ", value.strip().lower())


def looks_like_english_feedback(feedback: str | None) -> bool:
    if not feedback or not feedback.strip():
        return False

    normalized = f" {_normalize_text(feedback)} "
    if _normalize_text(feedback) in COMMON_FEEDBACK_TRANSLATIONS:
        return True

    english_hits = sum(1 for marker in ENGLISH_MARKERS if marker in normalized)
    albanian_hits = sum(1 for marker in ALBANIAN_MARKERS if marker in normalized)
    return english_hits >= 2 and english_hits > albanian_hits


def fallback_albanian_feedback(
    is_correct: bool | None = None,
    points_earned: int | None = None,
    max_points: int | None = None,
) -> str:
    if is_correct is True:
        return "Përgjigjja është e saktë dhe i përgjigjet drejtpërdrejt pyetjes."

    if is_correct is False or points_earned == 0:
        return "Përgjigjja nuk i plotëson kriteret e pyetjes dhe kërkon rishikim nga mësimdhënësi."

    if points_earned is not None and max_points and 0 < points_earned < max_points:
        return "Përgjigjja është pjesërisht e saktë, por ka nevojë për plotësim sipas kriterit të pyetjes."

    return "Përgjigjja kërkon rishikim nga mësimdhënësi."


def normalize_ai_feedback_for_display(
    feedback: str | None,
    is_correct: bool | None = None,
    points_earned: int | None = None,
    max_points: int | None = None,
) -> str | None:
    if not feedback or not feedback.strip():
        return feedback

    key = _normalize_text(feedback)
    if key in COMMON_FEEDBACK_TRANSLATIONS:
        return COMMON_FEEDBACK_TRANSLATIONS[key]

    if looks_like_english_feedback(feedback):
        return fallback_albanian_feedback(is_correct, points_earned, max_points)

    return feedback.strip()


def ensure_ai_feedback_in_albanian(
    feedback: str,
    context_payload: dict,
    is_correct: bool | None = None,
    points_earned: int | None = None,
    max_points: int | None = None,
) -> str:
    key = _normalize_text(feedback)
    if key in COMMON_FEEDBACK_TRANSLATIONS:
        return COMMON_FEEDBACK_TRANSLATIONS[key]

    if not looks_like_english_feedback(feedback):
        return feedback.strip()

    rewritten = _rewrite_feedback_with_openai(feedback, context_payload)
    if rewritten and not looks_like_english_feedback(rewritten):
        return rewritten

    return fallback_albanian_feedback(is_correct, points_earned, max_points)


def _rewrite_feedback_with_openai(feedback: str, context_payload: dict) -> str | None:
    if not settings.OPENAI_API_KEY:
        return None

    messages = [
        {
            "role": "system",
            "content": (
                "Ti rishkruan vetëm feedback pedagogjik për mësimdhënësin në gjuhën shqipe. "
                "Kthe vetëm JSON strikt me fushën feedback. "
                "Mos ndrysho vendimin, pikët ose kuptimin pedagogjik. "
                "Mos përkthe pyetjen, përgjigjen e pritur ose përgjigjen e nxënësit; nëse i citon, ruaji siç janë shkruar. "
                "Feedback-u duhet të jetë i qartë, profesional dhe i kuptueshëm për mësimdhënësin."
            ),
        },
        {
            "role": "user",
            "content": json.dumps(
                {
                    "feedback_to_rewrite": feedback,
                    "grading_context": context_payload,
                },
                ensure_ascii=False,
            ),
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
                "max_tokens": 220,
                "response_format": {"type": "json_object"},
            },
            timeout=30,
        )
        response.raise_for_status()
        content = (
            response.json()
            .get("choices", [{}])[0]
            .get("message", {})
            .get("content")
        )
        if not isinstance(content, str) or not content.strip():
            return None
        parsed = json.loads(content)
    except (httpx.HTTPError, json.JSONDecodeError, KeyError, TypeError):
        return None

    rewritten = parsed.get("feedback")
    if not isinstance(rewritten, str) or not rewritten.strip():
        return None
    return rewritten.strip()
