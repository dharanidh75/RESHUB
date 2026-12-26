"""Persist immutable approved steps and their execution checkpoints."""
from alembic import op
import sqlalchemy as sa

revision = "0004_agent_plans"
down_revision = "0003_conversations"


def upgrade():
    if sa.inspect(op.get_bind()).has_table("agent_plans"):
        return
    op.create_table("agent_plans",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("owner", sa.Integer, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("request_id", sa.String(36), nullable=False),
        sa.Column("scope", sa.Integer, sa.ForeignKey("folders.id", ondelete="CASCADE")),
        sa.Column("target", sa.Integer, sa.ForeignKey("folders.id", ondelete="CASCADE")),
        sa.Column("goal", sa.Text, nullable=False),
        sa.Column("steps", sa.JSON, nullable=False),
        sa.Column("receipts", sa.JSON, nullable=False),
        sa.Column("state", sa.String(12), nullable=False),
        sa.Column("position", sa.Integer, nullable=False),
        sa.Column("failure", sa.String(200)),
        sa.Column("pdf", sa.LargeBinary),
        sa.Column("created_at", sa.DateTime, nullable=False),
        sa.CheckConstraint("position BETWEEN 0 AND 32", name="ck_plan_position"),
        sa.CheckConstraint("state IN ('preview','running','failed','done','cancelled')", name="ck_plan_state"))
    op.create_index("uq_plan_request", "agent_plans", ["owner", "request_id"], unique=True)
    op.create_index("ix_plan_scope", "agent_plans", ["owner", "scope", "created_at"])


def downgrade():
    if op.get_bind().scalar(sa.text("SELECT count(*) FROM agent_plans")):
        raise RuntimeError("Archive agent plans before removing this table")
    op.drop_table("agent_plans")
