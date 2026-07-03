"""add online test sessions

Revision ID: 9a4c8e1d2f30
Revises: 8c7d2e1f4a6b
Create Date: 2026-07-03 01:35:00.000000

"""
from typing import Sequence, Union
import random

from alembic import op
import sqlalchemy as sa


revision: str = "9a4c8e1d2f30"
down_revision: Union[str, Sequence[str], None] = "8c7d2e1f4a6b"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _generate_code(existing: set[str]) -> str:
    rng = random.SystemRandom()
    for _ in range(1000):
        code = str(rng.randint(100000, 999999))
        if code not in existing:
            existing.add(code)
            return code
    raise RuntimeError("Could not generate a unique student code")


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    student_columns = {column["name"] for column in inspector.get_columns("students")}
    student_indexes = {index["name"] for index in inspector.get_indexes("students")}
    student_constraints = {constraint["name"] for constraint in inspector.get_unique_constraints("students")}

    if "student_code" not in student_columns:
        op.add_column("students", sa.Column("student_code", sa.String(length=20), nullable=True))

    students_table = sa.table(
        "students",
        sa.column("id", sa.Integer),
        sa.column("student_code", sa.String),
    )

    rows = bind.execute(sa.select(students_table.c.id, students_table.c.student_code)).fetchall()
    existing_codes = {row.student_code for row in rows if row.student_code}
    for row in rows:
        if not row.student_code:
            bind.execute(
                students_table.update()
                .where(students_table.c.id == row.id)
                .values(student_code=_generate_code(existing_codes))
            )

    op.alter_column("students", "student_code", existing_type=sa.String(length=20), nullable=False)

    if "ix_students_student_code" not in student_indexes:
        op.create_index(op.f("ix_students_student_code"), "students", ["student_code"], unique=False)

    if "uq_students_student_code" not in student_constraints:
        op.create_unique_constraint("uq_students_student_code", "students", ["student_code"])

    tables = inspector.get_table_names()
    if "test_sessions" not in tables:
        op.create_table(
            "test_sessions",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("test_id", sa.Integer(), nullable=False),
            sa.Column("classroom_id", sa.Integer(), nullable=False),
            sa.Column("teacher_id", sa.Integer(), nullable=False),
            sa.Column("session_code", sa.String(length=12), nullable=False),
            sa.Column("status", sa.String(length=20), server_default="waiting", nullable=False),
            sa.Column("started_at", sa.DateTime(), nullable=True),
            sa.Column("paused_at", sa.DateTime(), nullable=True),
            sa.Column("resumed_at", sa.DateTime(), nullable=True),
            sa.Column("ended_at", sa.DateTime(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.CheckConstraint(
                "status IN ('waiting', 'active', 'paused', 'ended')",
                name="ck_test_session_status",
            ),
            sa.ForeignKeyConstraint(["classroom_id"], ["classrooms.id"]),
            sa.ForeignKeyConstraint(["teacher_id"], ["users.id"]),
            sa.ForeignKeyConstraint(["test_id"], ["tests.id"]),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("session_code", name="uq_test_sessions_session_code"),
        )
        op.create_index(op.f("ix_test_sessions_id"), "test_sessions", ["id"], unique=False)
        op.create_index(op.f("ix_test_sessions_test_id"), "test_sessions", ["test_id"], unique=False)
        op.create_index(op.f("ix_test_sessions_classroom_id"), "test_sessions", ["classroom_id"], unique=False)
        op.create_index(op.f("ix_test_sessions_teacher_id"), "test_sessions", ["teacher_id"], unique=False)
        op.create_index(op.f("ix_test_sessions_session_code"), "test_sessions", ["session_code"], unique=False)
        op.create_index(op.f("ix_test_sessions_status"), "test_sessions", ["status"], unique=False)

    inspector = sa.inspect(bind)
    tables = inspector.get_table_names()
    if "student_attempts" not in tables:
        op.create_table(
            "student_attempts",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("session_id", sa.Integer(), nullable=False),
            sa.Column("test_id", sa.Integer(), nullable=False),
            sa.Column("student_id", sa.Integer(), nullable=False),
            sa.Column("status", sa.String(length=20), server_default="joined", nullable=False),
            sa.Column("score", sa.Integer(), nullable=True),
            sa.Column("max_score", sa.Integer(), nullable=True),
            sa.Column("percentage", sa.Float(), nullable=True),
            sa.Column("started_at", sa.DateTime(), nullable=True),
            sa.Column("submitted_at", sa.DateTime(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.CheckConstraint(
                "status IN ('joined', 'in_progress', 'submitted')",
                name="ck_student_attempt_status",
            ),
            sa.ForeignKeyConstraint(["session_id"], ["test_sessions.id"]),
            sa.ForeignKeyConstraint(["student_id"], ["students.id"]),
            sa.ForeignKeyConstraint(["test_id"], ["tests.id"]),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("session_id", "student_id", name="uq_student_attempt_session_student"),
        )
        op.create_index(op.f("ix_student_attempts_id"), "student_attempts", ["id"], unique=False)
        op.create_index(op.f("ix_student_attempts_session_id"), "student_attempts", ["session_id"], unique=False)
        op.create_index(op.f("ix_student_attempts_test_id"), "student_attempts", ["test_id"], unique=False)
        op.create_index(op.f("ix_student_attempts_student_id"), "student_attempts", ["student_id"], unique=False)
        op.create_index(op.f("ix_student_attempts_status"), "student_attempts", ["status"], unique=False)

    inspector = sa.inspect(bind)
    tables = inspector.get_table_names()
    if "student_answers" not in tables:
        op.create_table(
            "student_answers",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("attempt_id", sa.Integer(), nullable=False),
            sa.Column("question_id", sa.Integer(), nullable=False),
            sa.Column("selected_option_id", sa.Integer(), nullable=True),
            sa.Column("written_answer", sa.Text(), nullable=True),
            sa.Column("is_correct", sa.Boolean(), nullable=True),
            sa.Column("points_earned", sa.Integer(), server_default="0", nullable=False),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.ForeignKeyConstraint(["attempt_id"], ["student_attempts.id"]),
            sa.ForeignKeyConstraint(["question_id"], ["questions.id"]),
            sa.ForeignKeyConstraint(["selected_option_id"], ["question_options.id"]),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("attempt_id", "question_id", name="uq_student_answer_attempt_question"),
        )
        op.create_index(op.f("ix_student_answers_id"), "student_answers", ["id"], unique=False)
        op.create_index(op.f("ix_student_answers_attempt_id"), "student_answers", ["attempt_id"], unique=False)
        op.create_index(op.f("ix_student_answers_question_id"), "student_answers", ["question_id"], unique=False)
        op.create_index(op.f("ix_student_answers_selected_option_id"), "student_answers", ["selected_option_id"], unique=False)


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = inspector.get_table_names()

    if "student_answers" in tables:
        op.drop_index(op.f("ix_student_answers_selected_option_id"), table_name="student_answers")
        op.drop_index(op.f("ix_student_answers_question_id"), table_name="student_answers")
        op.drop_index(op.f("ix_student_answers_attempt_id"), table_name="student_answers")
        op.drop_index(op.f("ix_student_answers_id"), table_name="student_answers")
        op.drop_table("student_answers")

    inspector = sa.inspect(bind)
    tables = inspector.get_table_names()
    if "student_attempts" in tables:
        op.drop_index(op.f("ix_student_attempts_status"), table_name="student_attempts")
        op.drop_index(op.f("ix_student_attempts_student_id"), table_name="student_attempts")
        op.drop_index(op.f("ix_student_attempts_test_id"), table_name="student_attempts")
        op.drop_index(op.f("ix_student_attempts_session_id"), table_name="student_attempts")
        op.drop_index(op.f("ix_student_attempts_id"), table_name="student_attempts")
        op.drop_table("student_attempts")

    inspector = sa.inspect(bind)
    tables = inspector.get_table_names()
    if "test_sessions" in tables:
        op.drop_index(op.f("ix_test_sessions_status"), table_name="test_sessions")
        op.drop_index(op.f("ix_test_sessions_session_code"), table_name="test_sessions")
        op.drop_index(op.f("ix_test_sessions_teacher_id"), table_name="test_sessions")
        op.drop_index(op.f("ix_test_sessions_classroom_id"), table_name="test_sessions")
        op.drop_index(op.f("ix_test_sessions_test_id"), table_name="test_sessions")
        op.drop_index(op.f("ix_test_sessions_id"), table_name="test_sessions")
        op.drop_table("test_sessions")

    inspector = sa.inspect(bind)
    student_columns = {column["name"] for column in inspector.get_columns("students")}
    student_indexes = {index["name"] for index in inspector.get_indexes("students")}
    student_constraints = {constraint["name"] for constraint in inspector.get_unique_constraints("students")}

    if "uq_students_student_code" in student_constraints:
        op.drop_constraint("uq_students_student_code", "students", type_="unique")

    if "ix_students_student_code" in student_indexes:
        op.drop_index(op.f("ix_students_student_code"), table_name="students")

    if "student_code" in student_columns:
        op.drop_column("students", "student_code")
