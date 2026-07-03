"""add teacher ai grading overrides

Revision ID: d6e7f8a9b0c1
Revises: c4d5e6f7a8b9
Create Date: 2026-07-03 04:20:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "d6e7f8a9b0c1"
down_revision: Union[str, Sequence[str], None] = "c4d5e6f7a8b9"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _constraint_names(inspector: sa.Inspector) -> set[str]:
    return {
        constraint["name"]
        for constraint in inspector.get_check_constraints("student_answers")
        if constraint.get("name")
    }


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    answer_columns = {column["name"] for column in inspector.get_columns("student_answers")}
    if "teacher_points_override" not in answer_columns:
        op.add_column("student_answers", sa.Column("teacher_points_override", sa.Integer(), nullable=True))
    if "teacher_feedback_override" not in answer_columns:
        op.add_column("student_answers", sa.Column("teacher_feedback_override", sa.Text(), nullable=True))

    constraints = _constraint_names(inspector)
    if "ck_student_answer_graded_by" in constraints:
        op.drop_constraint("ck_student_answer_graded_by", "student_answers", type_="check")

    op.create_check_constraint(
        "ck_student_answer_graded_by",
        "student_answers",
        "graded_by IN ('system', 'ai', 'teacher')",
    )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    constraints = _constraint_names(inspector)
    if "ck_student_answer_graded_by" in constraints:
        op.drop_constraint("ck_student_answer_graded_by", "student_answers", type_="check")

    op.create_check_constraint(
        "ck_student_answer_graded_by",
        "student_answers",
        "graded_by IN ('system', 'ai')",
    )

    answer_columns = {column["name"] for column in inspector.get_columns("student_answers")}
    if "teacher_feedback_override" in answer_columns:
        op.drop_column("student_answers", "teacher_feedback_override")
    if "teacher_points_override" in answer_columns:
        op.drop_column("student_answers", "teacher_points_override")
