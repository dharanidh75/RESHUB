"""Persist optional request identities on tasks. Existing rows remain untouched."""
from alembic import op
import sqlalchemy as sa

revision = "0006_task_requests"
down_revision = "0005_calendar"


def upgrade():
    columns = {c["name"] for c in sa.inspect(op.get_bind()).get_columns("tasks")}
    for name, length in (("request_id", 36), ("request_digest", 64)):
        if name not in columns:
            op.add_column("tasks", sa.Column(name, sa.String(length), nullable=True))
    op.create_index("uq_task_request", "tasks", ["folder_id", "request_id"],
                    unique=True, if_not_exists=True,
                    postgresql_where=sa.text("request_id IS NOT NULL"),
                    sqlite_where=sa.text("request_id IS NOT NULL"))


def downgrade():
    if op.get_bind().scalar(sa.text("SELECT count(*) FROM tasks WHERE request_id IS NOT NULL")):
        raise RuntimeError("Preserve task request identities before downgrading")
    op.drop_index("uq_task_request", table_name="tasks")
    op.drop_column("tasks", "request_digest")
    op.drop_column("tasks", "request_id")
