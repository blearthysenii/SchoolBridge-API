"""add parent phone and final grade to students

Revision ID: 6f2a8d9c1b3e
Revises: f1b7d4c2a9e5
Create Date: 2026-07-01 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "6f2a8d9c1b3e"
down_revision: Union[str, Sequence[str], None] = "f1b7d4c2a9e5"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    columns = {column["name"] for column in inspector.get_columns("students")}

    if "parent_phone" not in columns:
        op.add_column("students", sa.Column("parent_phone", sa.String(length=30), nullable=True))

    if "final_grade" not in columns:
        op.add_column("students", sa.Column("final_grade", sa.Integer(), nullable=True))


def downgrade() -> None:
    """Downgrade schema."""
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    columns = {column["name"] for column in inspector.get_columns("students")}

    if "final_grade" in columns:
        op.drop_column("students", "final_grade")

    if "parent_phone" in columns:
        op.drop_column("students", "parent_phone")
