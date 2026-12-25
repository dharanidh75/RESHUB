"""Preserve legacy rows. Only new uploads have a known content digest."""
from alembic import op
import sqlalchemy as sa

revision = "0002_storage"
down_revision = "0001_deletion_intent"

SCOPES = {
    "folders": "user_id deleted_at created_at id",
    "resources": "folder_id deleted_at id",
    "notes": "folder_id deleted_at id",
    "tasks": "folder_id deleted_at id",
    "chat_history": "user_id folder_id session_id id",
    "audit_log": "user_id action created_at id",
    "feedback": "message_id",
    "external_resources": "folder_id",
}


def upgrade():
    inspector = sa.inspect(op.get_bind())
    if "content_sha256" not in {c["name"] for c in inspector.get_columns("resources")}:
        op.add_column("resources", sa.Column("content_sha256", sa.String(64), sa.CheckConstraint(
            "length(content_sha256) = 64", name="ck_resource_digest_length"), nullable=True))
    for table, fields in SCOPES.items():
        op.create_index(f"ix_{table}_scope", table, fields.split(), if_not_exists=True)
    active = sa.text("deleted_at IS NULL")
    pending = sa.text("indexed IS FALSE AND deleted_at IS NULL")
    op.create_index("ix_resources_pending", "resources", ["id"], if_not_exists=True,
                    postgresql_where=pending, sqlite_where=pending)
    op.create_index("uq_resources_active_digest", "resources", ["folder_id", "content_sha256"],
                    unique=True, if_not_exists=True, postgresql_where=active, sqlite_where=active)


def downgrade():
    op.drop_index("uq_resources_active_digest", table_name="resources")
    op.drop_index("ix_resources_pending", table_name="resources")
    for table in SCOPES:
        op.drop_index(f"ix_{table}_scope", table_name=table)
    op.drop_column("resources", "content_sha256")
