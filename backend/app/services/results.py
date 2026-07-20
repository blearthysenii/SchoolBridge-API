from datetime import datetime

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models.classroom import Classroom
from app.models.question import Question
from app.models.result import Result
from app.models.student import Student
from app.models.student_answer import StudentAnswer
from app.models.student_attempt import StudentAttempt
from app.models.test import Test
from app.models.user import User
from app.schemas.result import BatchAnswerItem, BatchResultCreate, TestResultUpdateRequest
from app.services.ai_feedback_language import normalize_ai_feedback_for_display
from app.services.student_statistics import calculate_student_statistics, sync_online_attempt_to_results


def _get_teacher_student_and_test(
    student_id: int,
    test_id: int,
    db: Session,
    current_user: User,
) -> tuple[Student, Test]:
    student = (
        db.query(Student)
        .join(Classroom)
        .filter(
            Student.id == student_id,
            Classroom.teacher_id == current_user.id,
        )
        .first()
    )
    if not student:
        raise HTTPException(status_code=404, detail="NxÃ«nÃ«si nuk u gjet")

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

    if student.classroom_id != test.classroom_id:
        raise HTTPException(
            status_code=400,
            detail="Nxenesi nuk i perket klases se ketij testi",
        )

    return student, test


def _load_test_questions(test_id: int, db: Session) -> list[Question]:
    return db.query(Question).filter(
        Question.test_id == test_id,
    ).order_by(Question.id).all()


def _effective_answer_points(answer: StudentAnswer) -> int:
    if answer.graded_by == "teacher" and answer.teacher_points_override is not None:
        return answer.teacher_points_override
    return answer.points_earned


def _student_answer_text(answer: StudentAnswer) -> str | None:
    if answer.written_answer:
        return answer.written_answer
    if answer.selected_option:
        return answer.selected_option.option_text
    return None


def _online_answer_rank(answer: StudentAnswer, attempt: StudentAttempt) -> tuple:
    teacher_rank = 1 if answer.graded_by == "teacher" and answer.teacher_points_override is not None else 0
    attempt_time = attempt.submitted_at or attempt.created_at or datetime.min
    answer_time = answer.created_at or datetime.min
    return (teacher_rank, attempt_time, answer_time, answer.id)


def _load_final_online_answers(
    student_id: int,
    test_id: int,
    question_ids: list[int],
    db: Session,
) -> dict[int, tuple[StudentAnswer, StudentAttempt]]:
    if not question_ids:
        return {}

    rows = (
        db.query(StudentAnswer, StudentAttempt)
        .join(StudentAttempt, StudentAnswer.attempt_id == StudentAttempt.id)
        .filter(
            StudentAttempt.student_id == student_id,
            StudentAttempt.test_id == test_id,
            StudentAttempt.status == "submitted",
            StudentAnswer.question_id.in_(question_ids),
        )
        .all()
    )

    selected: dict[int, tuple[StudentAnswer, StudentAttempt]] = {}
    for answer, attempt in rows:
        current = selected.get(answer.question_id)
        if not current or _online_answer_rank(answer, attempt) > _online_answer_rank(current[0], current[1]):
            selected[answer.question_id] = (answer, attempt)
    return selected


def _load_manual_results(
    student_id: int,
    question_ids: list[int],
    db: Session,
) -> dict[int, Result]:
    if not question_ids:
        return {}

    rows = db.query(Result).filter(
        Result.student_id == student_id,
        Result.question_id.in_(question_ids),
    ).all()
    return {result.question_id: result for result in rows}


def _question_state(
    question: Question,
    online_entry: tuple[StudentAnswer, StudentAttempt] | None,
    manual_result: Result | None,
) -> dict:
    if online_entry:
        answer, _attempt = online_entry
        effective_points = _effective_answer_points(answer)
        return {
            "question_id": question.id,
            "question_text": question.question_text,
            "question_type": question.question_type,
            "student_answer": _student_answer_text(answer),
            "expected_answer": question.expected_answer,
            "current_is_correct": answer.is_correct,
            "current_points": effective_points,
            "ai_points_earned": answer.points_earned,
            "max_points": question.points,
            "graded_by": answer.graded_by,
            "ai_feedback_for_teacher": normalize_ai_feedback_for_display(
                answer.ai_feedback_for_teacher,
                is_correct=answer.is_correct,
                points_earned=effective_points,
                max_points=question.points,
            ),
            "ai_confidence": answer.ai_confidence,
            "teacher_points_override": answer.teacher_points_override,
            "teacher_feedback_override": answer.teacher_feedback_override,
            "needs_teacher_review": answer.needs_teacher_review,
            "source_type": "online",
            "answer_id": answer.id,
            "result_id": manual_result.id if manual_result else None,
        }

    if manual_result:
        return {
            "question_id": question.id,
            "question_text": question.question_text,
            "question_type": question.question_type,
            "student_answer": None,
            "expected_answer": question.expected_answer,
            "current_is_correct": manual_result.is_correct,
            "current_points": question.points if manual_result.is_correct else 0,
            "ai_points_earned": None,
            "max_points": question.points,
            "graded_by": "manual",
            "ai_feedback_for_teacher": None,
            "ai_confidence": None,
            "teacher_points_override": None,
            "teacher_feedback_override": None,
            "needs_teacher_review": False,
            "source_type": "manual",
            "answer_id": None,
            "result_id": manual_result.id,
        }

    return {
        "question_id": question.id,
        "question_text": question.question_text,
        "question_type": question.question_type,
        "student_answer": None,
        "expected_answer": question.expected_answer,
        "current_is_correct": None,
        "current_points": None,
        "ai_points_earned": None,
        "max_points": question.points,
        "graded_by": None,
        "ai_feedback_for_teacher": None,
        "ai_confidence": None,
        "teacher_points_override": None,
        "teacher_feedback_override": None,
        "needs_teacher_review": False,
        "source_type": None,
        "answer_id": None,
        "result_id": None,
    }


def get_test_result_state(
    student_id: int,
    test_id: int,
    db: Session,
    current_user: User,
) -> dict:
    student, _test = _get_teacher_student_and_test(student_id, test_id, db, current_user)
    questions = _load_test_questions(test_id, db)
    question_ids = [question.id for question in questions]
    online_answers = _load_final_online_answers(student.id, test_id, question_ids, db)
    manual_results = _load_manual_results(student.id, question_ids, db)

    question_states = [
        _question_state(
            question,
            online_answers.get(question.id),
            manual_results.get(question.id),
        )
        for question in questions
    ]

    answered = [item for item in question_states if item["current_is_correct"] is not None]
    correct = sum(1 for item in answered if item["current_is_correct"] is True)
    submitted = len(answered)

    return {
        "student_id": student.id,
        "test_id": test_id,
        "has_existing_results": any(item["source_type"] for item in question_states),
        "submitted": submitted,
        "correct": correct,
        "incorrect": submitted - correct,
        "score": round((correct / submitted) * 100) if submitted > 0 else 0,
        "questions": question_states,
    }


def _validate_test_result_answers(
    answers: list[BatchAnswerItem],
    questions: list[Question],
) -> dict[int, Question]:
    question_map = {question.id: question for question in questions}
    submitted_question_ids = [answer.question_id for answer in answers]

    if len(submitted_question_ids) != len(set(submitted_question_ids)):
        raise HTTPException(
            status_code=400,
            detail="Ka pyetje tÃ« pÃ«rsÃ«ritura nÃ« dorÃ«zim",
        )

    invalid_ids = set(submitted_question_ids) - set(question_map.keys())
    if invalid_ids:
        raise HTTPException(
            status_code=400,
            detail=f"Pyetjet nuk u gjetÃ«n nÃ« test: {sorted(invalid_ids)}",
        )

    return question_map


def _recalculate_attempt_score(attempt: StudentAttempt, db: Session) -> None:
    rows = (
        db.query(StudentAnswer, Question)
        .join(Question, StudentAnswer.question_id == Question.id)
        .filter(StudentAnswer.attempt_id == attempt.id)
        .all()
    )
    score = sum(_effective_answer_points(answer) for answer, _question in rows)
    max_score = sum(question.points for _answer, question in rows)
    attempt.score = score
    attempt.max_score = max_score
    attempt.percentage = round((score / max_score) * 100, 2) if max_score else 0


def _teacher_override_points(answer_data: BatchAnswerItem, question: Question) -> int:
    if answer_data.points_earned is None:
        return question.points if answer_data.is_correct else 0

    if answer_data.points_earned < 0 or answer_data.points_earned > question.points:
        raise HTTPException(
            status_code=400,
            detail=f"Piket duhet te jene midis 0 dhe {question.points}",
        )

    return answer_data.points_earned


def update_test_results(
    student_id: int,
    test_id: int,
    update_data: TestResultUpdateRequest,
    db: Session,
    current_user: User,
) -> dict:
    student, _test = _get_teacher_student_and_test(student_id, test_id, db, current_user)
    questions = _load_test_questions(test_id, db)
    question_map = _validate_test_result_answers(update_data.answers, questions)
    question_ids = [question.id for question in questions]
    online_answers = _load_final_online_answers(student.id, test_id, question_ids, db)
    manual_results = _load_manual_results(student.id, question_ids, db)

    touched_attempts: dict[int, StudentAttempt] = {}

    for answer_data in update_data.answers:
        question = question_map[answer_data.question_id]
        online_entry = online_answers.get(question.id)

        if online_entry:
            answer, attempt = online_entry
            answer.teacher_points_override = _teacher_override_points(answer_data, question)
            answer.is_correct = answer_data.is_correct
            answer.needs_teacher_review = False
            answer.graded_by = "teacher"
            touched_attempts[attempt.id] = attempt
            continue

        result = manual_results.get(question.id)
        if result:
            result.is_correct = answer_data.is_correct
        else:
            result = Result(
                student_id=student.id,
                question_id=question.id,
                is_correct=answer_data.is_correct,
            )
            db.add(result)
            manual_results[question.id] = result

    db.flush()

    for attempt in touched_attempts.values():
        _recalculate_attempt_score(attempt, db)
        sync_online_attempt_to_results(attempt, db)

    calculate_student_statistics(student.id, db)
    db.commit()

    return get_test_result_state(student.id, test_id, db, current_user)


def submit_batch_results(
    batch_data: BatchResultCreate,
    db: Session,
    current_user: User,
) -> dict:
    student, _test = _get_teacher_student_and_test(
        batch_data.student_id,
        batch_data.test_id,
        db,
        current_user,
    )

    # Mbrojtje ndaj pyetjeve të përsëritura brenda të njëjtit dorëzim
    submitted_question_ids = [a.question_id for a in batch_data.answers]
    if len(submitted_question_ids) != len(set(submitted_question_ids)):
        raise HTTPException(
            status_code=400,
            detail="Ka pyetje të përsëritura në dorëzim",
        )

    # Verifiko që të gjitha pyetjet i përkasin testit
    valid_questions = (
        db.query(Question)
        .filter(
            Question.id.in_(submitted_question_ids),
            Question.test_id == batch_data.test_id,
        )
        .all()
    )
    valid_question_ids = {q.id for q in valid_questions}
    invalid_ids = set(submitted_question_ids) - valid_question_ids
    if invalid_ids:
        raise HTTPException(
            status_code=400,
            detail=f"Pyetjet nuk u gjetën në test: {sorted(invalid_ids)}",
        )

    # Mbrojtje ndaj ridorëzimit për pyetje që kanë tashmë përgjigje
    existing = (
        db.query(Result)
        .filter(
            Result.student_id == batch_data.student_id,
            Result.question_id.in_(submitted_question_ids),
        )
        .all()
    )
    if existing:
        duplicate_question_ids = sorted({r.question_id for r in existing})
        raise HTTPException(
            status_code=400,
            detail=f"Rezultatet ekzistojnë tashmë për pyetjet: {duplicate_question_ids}",
        )

    online_answers = _load_final_online_answers(
        student.id,
        batch_data.test_id,
        submitted_question_ids,
        db,
    )
    if online_answers:
        duplicate_question_ids = sorted(online_answers.keys())
        raise HTTPException(
            status_code=400,
            detail=(
                "Ekzistojnë përgjigje online për këto pyetje. "
                f"Përdorni përditësimin e rezultateve: {duplicate_question_ids}"
            ),
        )

    new_results = [
        Result(
            student_id=batch_data.student_id,
            question_id=answer.question_id,
            is_correct=answer.is_correct,
        )
        for answer in batch_data.answers
    ]

    db.add_all(new_results)
    db.flush()
    calculate_student_statistics(batch_data.student_id, db)
    db.commit()
    for result in new_results:
        db.refresh(result)

    total = len(new_results)
    correct = sum(1 for r in new_results if r.is_correct)

    return {
        "submitted": total,
        "correct": correct,
        "incorrect": total - correct,
        "score": round((correct / total) * 100) if total > 0 else 0,
        "results": new_results,
    }
