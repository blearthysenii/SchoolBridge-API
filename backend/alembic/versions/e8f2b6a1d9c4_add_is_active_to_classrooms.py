"""add is_active to classrooms

Revision ID: e8f2b6a1d9c4
Revises: d31826a3b647
Create Date: 2026-06-29 13:55:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "e8f2b6a1d9c4"
down_revision: Union[str, Sequence[str], None] = "d31826a3b647"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    columns = {column["name"] for column in inspector.get_columns("classrooms")}
    indexes = {index["name"] for index in inspector.get_indexes("classrooms")}

    if "is_active" not in columns:
        op.add_column(
            "classrooms",
            sa.Column("is_active", sa.Boolean(), server_default="true", nullable=False),
        )

    if "ix_classrooms_is_active" not in indexes:
        op.create_index(op.f("ix_classrooms_is_active"), "classrooms", ["is_active"], unique=False)


def downgrade() -> None:
    """Downgrade schema."""
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    columns = {column["name"] for column in inspector.get_columns("classrooms")}
    indexes = {index["name"] for index in inspector.get_indexes("classrooms")}

    if "ix_classrooms_is_active" in indexes:
        op.drop_index(op.f("ix_classrooms_is_active"), table_name="classrooms")

    if "is_active" in columns:
        op.drop_column("classrooms", "is_active")
