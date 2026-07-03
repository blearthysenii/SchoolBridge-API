"""add ai session analyses

Revision ID: b2e7f8c9a1d4
Revises: 9a4c8e1d2f30
Create Date: 2026-07-03 02:10:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "b2e7f8c9a1d4"
down_revision: Union[str, Sequence[str], None] = "9a4c8e1d2f30"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    if "ai_session_analyses" not in inspector.get_table_names():
        op.create_table(
            "ai_session_analyses",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("session_id", sa.Integer(), nullable=False),
            sa.Column("teacher_id", sa.Integer(), nullable=False),
            sa.Column("analysis_text", sa.Text(), nullable=False),
            sa.Column("model_name", sa.String(length=100), nullable=False),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("updated_at", sa.DateTime(), nullable=False),
            sa.ForeignKeyConstraint(["session_id"], ["test_sessions.id"]),
            sa.ForeignKeyConstraint(["teacher_id"], ["users.id"]),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("session_id", name="uq_ai_session_analysis_session_id"),
        )
        op.create_index(op.f("ix_ai_session_analyses_id"), "ai_session_analyses", ["id"], unique=False)
        op.create_index(op.f("ix_ai_session_analyses_session_id"), "ai_session_analyses", ["session_id"], unique=False)
        op.create_index(op.f("ix_ai_session_analyses_teacher_id"), "ai_session_analyses", ["teacher_id"], unique=False)


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    if "ai_session_analyses" in inspector.get_table_names():
        op.drop_index(op.f("ix_ai_session_analyses_teacher_id"), table_name="ai_session_analyses")
        op.drop_index(op.f("ix_ai_session_analyses_session_id"), table_name="ai_session_analyses")
        op.drop_index(op.f("ix_ai_session_analyses_id"), table_name="ai_session_analyses")
        op.drop_table("ai_session_analyses")
