from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models.classroom import Classroom
from app.models.concept import Concept
from app.models.question import Question
from app.models.result import Result
from app.models.student import Student
from app.models.subject import Subject
from app.models.test import Test
from app.models.user import User


def get_test_analytics(test_id: int, db: Session, current_user: User) -> dict:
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

    classroom = db.query(Classroom).filter(Classroom.id == test.classroom_id).first()
    subject = db.query(Subject).filter(Subject.id == test.subject_id).first()

    # Fetch all questions with their concepts ordered by id (stable Q-numbering)
    questions_with_concepts = (
        db.query(Question, Concept)
        .join(Concept, Question.concept_id == Concept.id)
        .filter(Question.test_id == test_id)
        .order_by(Question.id)
        .all()
    )
    question_ids = [q.id for q, _ in questions_with_concepts]
    total_questions = len(questions_with_concepts)

    # Computed once, reused in both the empty and normal response paths
    total_students = db.query(Student).filter(
        Student.classroom_id == test.classroom_id
    ).count()

    empty_response = {
        "test_id": test.id,
        "test_title": test.title,
        "subject_name": subject.name if subject else "",
        "classroom_name": classroom.name if classroom else "",
        "total_students": total_students,
        "students_completed": 0,
        "average_score": 0,
        "student_ranking": [],
        "question_stats": [],
        "concept_stats": [],
        "weakest_concepts": [],
        "strongest_concepts": [],
    }

    if total_questions == 0:
        return empty_response

    rows = (
        db.query(Result, Student, Question, Concept)
        .join(Student, Result.student_id == Student.id)
        .join(Question, Result.question_id == Question.id)
        .join(Concept, Question.concept_id == Concept.id)
        .filter(Result.question_id.in_(question_ids))
        .all()
    )

    if not rows:
        return empty_response

    # Pre-populate ALL questions so unanswered ones still appear in the output
    question_stats_map: dict[int, dict] = {
        q.id: {
            "question_id": q.id,
            "question_text": q.question_text,
            "concept_id": c.id,
            "concept_name": c.name,
            "correct": 0,
            "total": 0,
        }
        for q, c in questions_with_concepts
    }

    # Single pass over rows for all three aggregations
    student_stats: dict[int, dict] = {}
    concept_stats_map: dict[int, dict] = {}

    for result, student, question, concept in rows:
        # Student
        if student.id not in student_stats:
            student_stats[student.id] = {
                "student_id": student.id,
                "student_name": student.full_name,
                "correct": 0,
                "total": total_questions,
            }
        if result.is_correct:
            student_stats[student.id]["correct"] += 1

        # Question (already in map — just update counts)
        question_stats_map[question.id]["total"] += 1
        if result.is_correct:
            question_stats_map[question.id]["correct"] += 1

        # Concept
        if concept.id not in concept_stats_map:
            concept_stats_map[concept.id] = {
                "concept_id": concept.id,
                "concept_name": concept.name,
                "correct": 0,
                "total": 0,
            }
        concept_stats_map[concept.id]["total"] += 1
        if result.is_correct:
            concept_stats_map[concept.id]["correct"] += 1

    # Student ranking
    student_ranking = []
    for stats in student_stats.values():
        score = round((stats["correct"] / stats["total"]) * 100)
        student_ranking.append({
            "student_id": stats["student_id"],
            "student_name": stats["student_name"],
            "correct": stats["correct"],
            "total": stats["total"],
            "score": score,
        })
    student_ranking.sort(key=lambda x: x["score"], reverse=True)
    for i, entry in enumerate(student_ranking):
        entry["rank"] = i + 1

    students_completed = len(student_ranking)
    average_score = (
        round(sum(s["score"] for s in student_ranking) / students_completed)
        if students_completed > 0
        else 0
    )

    # Question stats — assign stable Q-numbers by question_id order, then sort for display
    question_stats = []
    for stats in question_stats_map.values():
        success_rate = (
            round((stats["correct"] / stats["total"]) * 100)
            if stats["total"] > 0
            else 0
        )
        question_stats.append({**stats, "success_rate": success_rate})
    question_stats.sort(key=lambda x: x["question_id"])
    for i, q in enumerate(question_stats):
        q["question_number"] = i + 1
    question_stats.sort(key=lambda x: x["success_rate"])

    # Concept stats sorted ascending by success_rate
    concept_stats = []
    for stats in concept_stats_map.values():
        success_rate = (
            round((stats["correct"] / stats["total"]) * 100)
            if stats["total"] > 0
            else 0
        )
        concept_stats.append({
            **stats,
            "success_rate": success_rate,
            "is_gap": success_rate < 60,
        })
    concept_stats.sort(key=lambda x: x["success_rate"])

    # Non-overlapping weakest / strongest
    weakest_concepts = concept_stats[:3]
    weakest_ids = {c["concept_id"] for c in weakest_concepts}
    strongest_concepts = [
        c for c in reversed(concept_stats) if c["concept_id"] not in weakest_ids
    ][:3]

    return {
        "test_id": test.id,
        "test_title": test.title,
        "subject_name": subject.name if subject else "",
        "classroom_name": classroom.name if classroom else "",
        "total_students": total_students,
        "students_completed": students_completed,
        "average_score": average_score,
        "student_ranking": student_ranking,
        "question_stats": question_stats,
        "concept_stats": concept_stats,
        "weakest_concepts": weakest_concepts,
        "strongest_concepts": strongest_concepts,
    }
