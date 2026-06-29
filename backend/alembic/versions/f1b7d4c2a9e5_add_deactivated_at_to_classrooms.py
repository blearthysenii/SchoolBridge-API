"""add deactivated_at to classrooms

Revision ID: f1b7d4c2a9e5
Revises: e8f2b6a1d9c4
Create Date: 2026-06-29 14:20:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "f1b7d4c2a9e5"
down_revision: Union[str, Sequence[str], None] = "e8f2b6a1d9c4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    columns = {column["name"] for column in inspector.get_columns("classrooms")}

    if "deactivated_at" not in columns:
        op.add_column("classrooms", sa.Column("deactivated_at", sa.DateTime(), nullable=True))


def downgrade() -> None:
    """Downgrade schema."""
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    columns = {column["name"] for column in inspector.get_columns("classrooms")}

    if "deactivated_at" in columns:
        op.drop_column("classrooms", "deactivated_at")
