import sqlalchemy as sa

from alembic import op

revision = "f32bc67a8d19"
down_revision = "d6ba7613ec12"


def upgrade() -> None:
    op.create_table(
        "task_completions",
        sa.Column(
            "task_id",
            sa.Integer,
            sa.ForeignKey("tasks.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "user_id", sa.Integer, sa.ForeignKey("users.id"), primary_key=True
        ),
    )
    # Для старых задач известны только текущие исполнители.
    op.execute("""
        INSERT INTO task_completions (task_id, user_id)
        SELECT m.task_id, m.user_id
        FROM task_members AS m
        JOIN tasks AS t ON t.id = m.task_id
        WHERE t.status = 'done'
    """)


def downgrade() -> None:
    op.drop_table("task_completions")
