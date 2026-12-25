"""Add a recoverable account deletion marker to existing ResHub installations."""
from alembic import op
import sqlalchemy as sa

revision = "0001_deletion_intent"
down_revision = None


def upgrade():
    connection = op.get_bind()
    columns = {c["name"]: c for c in sa.inspect(connection).get_columns("users")}
    if "deletion_requested_at" not in columns:
        op.add_column("users", sa.Column("deletion_requested_at", sa.DateTime(), nullable=True))
    else:
        column = columns["deletion_requested_at"]
        if not column["nullable"] or not isinstance(column["type"], sa.DateTime):
            raise RuntimeError("Unexpected users.deletion_requested_at schema")
    indexes = sa.inspect(connection).get_indexes("users")
    if not any(i["name"] == "ix_users_pending_deletion" for i in indexes):
        op.create_index("ix_users_pending_deletion", "users", ["deletion_requested_at"],
                        postgresql_where=sa.text("deletion_requested_at IS NOT NULL"))


def downgrade():
    if op.get_bind().scalar(sa.text("SELECT count(*) FROM users WHERE deletion_requested_at IS NOT NULL")):
        raise RuntimeError("Complete pending deletions before downgrade")
    op.drop_index("ix_users_pending_deletion", table_name="users")
    op.drop_column("users", "deletion_requested_at")
