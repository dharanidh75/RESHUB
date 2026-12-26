"""Add optional calendar metadata without rewriting existing task deadlines."""
import sqlalchemy as sa
from alembic import op

revision = "0005_calendar"
down_revision = "0004_agent_plans"


def upgrade():
    if not sa.inspect(op.get_bind()).has_table("task_slots"):
        op.create_table("task_slots",
            sa.Column("task_id", sa.Integer, sa.ForeignKey("tasks.id", ondelete="CASCADE"), primary_key=True),
            sa.Column("starts_at", sa.DateTime, nullable=False),
            sa.Column("zone", sa.String(64), nullable=False),
            sa.Column("kind", sa.String(12), nullable=False),
            sa.Column("remind_at", sa.DateTime),
            sa.Column("series", sa.String(36)),
            sa.CheckConstraint("kind IN ('task','study','milestone')", name="ck_slot_kind"),
            sa.CheckConstraint("remind_at IS NULL OR remind_at <= starts_at", name="ck_slot_reminder"))
        op.create_index("ix_slot_start", "task_slots", ["starts_at"])
        op.create_index("ix_slot_reminder", "task_slots", ["remind_at"])
    op.create_index("ix_tasks_deadline", "tasks", ["folder_id", "deadline"], if_not_exists=True)


def downgrade():
    if op.get_bind().scalar(sa.text("SELECT count(*) FROM task_slots")):
        raise RuntimeError("Archive calendar data before downgrading")
    op.drop_index("ix_tasks_deadline", table_name="tasks")
    op.drop_table("task_slots")
