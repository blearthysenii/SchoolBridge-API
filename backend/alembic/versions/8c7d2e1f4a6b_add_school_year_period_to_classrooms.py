"""add school year period to classrooms

Revision ID: 8c7d2e1f4a6b
Revises: 6f2a8d9c1b3e
Create Date: 2026-07-02 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "8c7d2e1f4a6b"
down_revision: Union[str, Sequence[str], None] = "6f2a8d9c1b3e"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    columns = {column["name"] for column in inspector.get_columns("classrooms")}

    if "start_month" not in columns:
        op.add_column("classrooms", sa.Column("start_month", sa.String(length=20), nullable=True))

    if "start_year" not in columns:
        op.add_column("classrooms", sa.Column("start_year", sa.Integer(), nullable=True))

    if "end_month" not in columns:
        op.add_column("classrooms", sa.Column("end_month", sa.String(length=20), nullable=True))

    if "end_year" not in columns:
        op.add_column("classrooms", sa.Column("end_year", sa.Integer(), nullable=True))


def downgrade() -> None:
    """Downgrade schema."""
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    columns = {column["name"] for column in inspector.get_columns("classrooms")}

    if "end_year" in columns:
        op.drop_column("classrooms", "end_year")

    if "end_month" in columns:
        op.drop_column("classrooms", "end_month")

    if "start_year" in columns:
        op.drop_column("classrooms", "start_year")

    if "start_month" in columns:
        op.drop_column("classrooms", "start_month")
