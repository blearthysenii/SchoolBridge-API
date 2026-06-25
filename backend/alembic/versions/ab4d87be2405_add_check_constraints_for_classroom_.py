"""add check constraints for classroom grade and question points

Revision ID: ab4d87be2405
Revises: 12793e22f58d
Create Date: 2026-06-25 12:29:09.041467

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'ab4d87be2405'
down_revision: Union[str, Sequence[str], None] = '12793e22f58d'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_check_constraint(
        "ck_classroom_grade_range",
        "classrooms",
        "grade >= 1 AND grade <= 5",
    )
    op.create_check_constraint(
        "ck_question_points_positive",
        "questions",
        "points >= 1",
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint("ck_question_points_positive", "questions", type_="check")
    op.drop_constraint("ck_classroom_grade_range", "classrooms", type_="check")
