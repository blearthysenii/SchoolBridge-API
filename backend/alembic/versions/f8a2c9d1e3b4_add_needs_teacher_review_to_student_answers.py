"""add needs teacher review to student answers

Revision ID: f8a2c9d1e3b4
Revises: d6e7f8a9b0c1
Create Date: 2026-07-03 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "f8a2c9d1e3b4"
down_revision: Union[str, Sequence[str], None] = "d6e7f8a9b0c1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    columns = {column["name"] for column in inspector.get_columns("student_answers")}

    if "needs_teacher_review" not in columns:
        op.add_column(
            "student_answers",
            sa.Column(
                "needs_teacher_review",
                sa.Boolean(),
                nullable=False,
                server_default=sa.false(),
            ),
        )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    columns = {column["name"] for column in inspector.get_columns("student_answers")}

    if "needs_teacher_review" in columns:
        op.drop_column("student_answers", "needs_teacher_review")
