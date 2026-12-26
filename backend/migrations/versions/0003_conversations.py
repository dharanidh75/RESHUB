"""Build session metadata without rewriting historical messages or feedback."""
from alembic import op
import sqlalchemy as sa

revision = "0003_conversations"
down_revision = "0002_storage"


def upgrade():
    if not sa.inspect(op.get_bind()).has_table("conversations"):
        op.create_table("conversations",
            sa.Column("id", sa.Integer, primary_key=True),
            sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("folder_id", sa.Integer, sa.ForeignKey("folders.id", ondelete="CASCADE")),
            sa.Column("session_id", sa.String(64), nullable=False),
            sa.Column("title", sa.String(200)),
            sa.Column("first_id", sa.Integer, nullable=False),
            sa.Column("last_id", sa.Integer, nullable=False),
            sa.Column("turns", sa.Integer, nullable=False),
            sa.Column("summary", sa.Text),
            sa.Column("claim", sa.String(36)),
            sa.Column("claimed_at", sa.DateTime),
            sa.Column("checkpoint", sa.Integer, nullable=False),
            sa.CheckConstraint("turns >= 0 AND checkpoint BETWEEN 0 AND turns", name="ck_chat_progress"))
        op.create_index("uq_chat_project", "conversations", ["user_id", "folder_id", "session_id"], unique=True)
        condition = sa.text("folder_id IS NULL")
        op.create_index("uq_chat_global", "conversations", ["user_id", "session_id"], unique=True,
                        postgresql_where=condition, sqlite_where=condition)
        op.create_index("ix_chat_recent", "conversations", ["user_id", "folder_id", "last_id"])
    op.execute("""
        INSERT INTO conversations(user_id, folder_id, session_id, title, first_id, last_id, turns, checkpoint)
        SELECT m.user_id, m.folder_id, m.session_id, m.session_title, h.first_id, h.last_id, h.n, h.n
        FROM chat_history m JOIN (
            SELECT min(id) AS first_id, max(id) AS last_id,
                   sum(CASE WHEN role='assistant' THEN 1 ELSE 0 END) AS n
            FROM chat_history GROUP BY user_id, folder_id, session_id
        ) h ON m.id=h.first_id WHERE true ON CONFLICT DO NOTHING
    """)


def downgrade():
    op.execute("""UPDATE chat_history SET session_title =
        (SELECT title FROM conversations WHERE first_id=chat_history.id)
        WHERE id IN (SELECT first_id FROM conversations)""")
    op.drop_table("conversations")
