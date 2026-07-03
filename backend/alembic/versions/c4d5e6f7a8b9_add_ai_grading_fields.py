"""add ai grading fields

Revision ID: c4d5e6f7a8b9
Revises: b2e7f8c9a1d4
Create Date: 2026-07-03 02:45:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "c4d5e6f7a8b9"
down_revision: Union[str, Sequence[str], None] = "b2e7f8c9a1d4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    question_columns = {column["name"] for column in inspector.get_columns("questions")}
    if "expected_answer" not in question_columns:
        op.add_column("questions", sa.Column("expected_answer", sa.Text(), nullable=True))

    answer_columns = {column["name"] for column in inspector.get_columns("student_answers")}
    if "ai_feedback_for_teacher" not in answer_columns:
        op.add_column("student_answers", sa.Column("ai_feedback_for_teacher", sa.Text(), nullable=True))
    if "ai_confidence" not in answer_columns:
        op.add_column("student_answers", sa.Column("ai_confidence", sa.Float(), nullable=True))
    if "graded_by" not in answer_columns:
        op.add_column(
            "student_answers",
            sa.Column("graded_by", sa.String(length=20), server_default="system", nullable=False),
        )

    constraints = {constraint["name"] for constraint in inspector.get_check_constraints("student_answers")}
    if "ck_student_answer_graded_by" not in constraints:
        op.create_check_constraint(
            "ck_student_answer_graded_by",
            "student_answers",
            "graded_by IN ('system', 'ai')",
        )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    constraints = {constraint["name"] for constraint in inspector.get_check_constraints("student_answers")}
    if "ck_student_answer_graded_by" in constraints:
        op.drop_constraint("ck_student_answer_graded_by", "student_answers", type_="check")

    answer_columns = {column["name"] for column in inspector.get_columns("student_answers")}
    if "graded_by" in answer_columns:
        op.drop_column("student_answers", "graded_by")
    if "ai_confidence" in answer_columns:
        op.drop_column("student_answers", "ai_confidence")
    if "ai_feedback_for_teacher" in answer_columns:
        op.drop_column("student_answers", "ai_feedback_for_teacher")

    question_columns = {column["name"] for column in inspector.get_columns("questions")}
    if "expected_answer" in question_columns:
        op.drop_column("questions", "expected_answer")
