from sqlalchemy import create_engine, Column, Integer, String, Boolean, Text, DateTime, ForeignKey, JSON, Index, text, CheckConstraint, LargeBinary
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, relationship, deferred
from datetime import datetime
from settings import DATABASE_URL

connect_args = {
    "connect_timeout": 10,
    "sslmode": "require"
}

engine = create_engine(
    DATABASE_URL,
    pool_size=10,
    max_overflow=20,
    pool_pre_ping=True,
    pool_recycle=280,
    pool_timeout=30,
    connect_args=connect_args,
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


class User(Base):
    deletion_requested_at = Column(DateTime, nullable=True)
    __table_args__ = (Index("ix_users_pending_deletion", deletion_requested_at, postgresql_where=deletion_requested_at.is_not(None)),)
    __tablename__ = "users"
    id           = Column(Integer, primary_key=True, index=True)
    firebase_uid = Column(String(255), unique=True, nullable=True)
    username     = Column(String(100), unique=False, nullable=False) # Not unique because multiple users might have same display name in Google
    email        = Column(String(150), unique=True, nullable=False)
    hashed_pw    = Column(String(255), nullable=True)
    unique_id    = Column(String(100), unique=True, nullable=True)
    created_at   = Column(DateTime, default=datetime.utcnow)
    folders      = relationship("Folder", back_populates="owner", cascade="all, delete")
    chat_history = relationship("ChatHistory", cascade="all, delete", primaryjoin="User.id == ChatHistory.user_id")



class Folder(Base):
    __tablename__ = "folders"
    __table_args__ = (
        Index("ix_folders_scope", "user_id", "deleted_at", "created_at", "id"),
    )
    id          = Column(Integer, primary_key=True, index=True)
    name        = Column(String(200), nullable=False)
    description = Column(Text, nullable=True)
    user_id     = Column(Integer, ForeignKey("users.id"), nullable=False)
    created_at  = Column(DateTime, default=datetime.utcnow)
    deleted_at  = Column(DateTime, nullable=True)
    is_archived = Column(Boolean, default=False, nullable=False)
    owner       = relationship("User", back_populates="folders")
    resources   = relationship("Resource", back_populates="folder", cascade="all, delete")
    notes       = relationship("Note", back_populates="folder", cascade="all, delete")
    tasks       = relationship("Task", back_populates="folder", cascade="all, delete")
    history     = relationship("ChatHistory", back_populates="folder", cascade="all, delete")
    external_resources = relationship("ExternalResource", back_populates="folder", cascade="all, delete")


class Resource(Base):
    __tablename__ = "resources"
    __table_args__ = (
        Index("ix_resources_scope", "folder_id", "deleted_at", "id"),
        Index("ix_resources_pending", "id", postgresql_where=text("indexed IS FALSE AND deleted_at IS NULL"),
              sqlite_where=text("indexed IS FALSE AND deleted_at IS NULL")),
        Index("uq_resources_active_digest", "folder_id", "content_sha256", unique=True,
              postgresql_where=text("deleted_at IS NULL"), sqlite_where=text("deleted_at IS NULL")),
    )
    id          = Column(Integer, primary_key=True, index=True)
    filename    = Column(String(255), nullable=False)
    content_sha256 = Column(String(64), CheckConstraint(
        "length(content_sha256) = 64", name="ck_resource_digest_length"), nullable=True)
    filepath    = Column(String(500), nullable=False)
    folder_id   = Column(Integer, ForeignKey("folders.id"), nullable=False)
    uploaded_at = Column(DateTime, default=datetime.utcnow)
    deleted_at  = Column(DateTime, nullable=True)
    indexed     = Column(Boolean, default=False)
    folder      = relationship("Folder", back_populates="resources")


class Note(Base):
    __tablename__ = "notes"
    __table_args__ = (
        Index("ix_notes_scope", "folder_id", "deleted_at", "id"),
    )
    id         = Column(Integer, primary_key=True, index=True)
    title      = Column(String(300), nullable=False, default="Untitled Note")
    content    = Column(Text, nullable=True)
    folder_id  = Column(Integer, ForeignKey("folders.id"), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    deleted_at = Column(DateTime, nullable=True)
    folder     = relationship("Folder", back_populates="notes")


class Task(Base):
    __tablename__ = "tasks"
    __table_args__ = (
        Index("ix_tasks_scope", "folder_id", "deleted_at", "id"),
    )
    id          = Column(Integer, primary_key=True, index=True)
    text        = Column(String(500), nullable=False)
    completed   = Column(Boolean, default=False)
    deadline    = Column(DateTime, nullable=True)
    folder_id   = Column(Integer, ForeignKey("folders.id"), nullable=False)
    created_at  = Column(DateTime, default=datetime.utcnow)
    deleted_at  = Column(DateTime, nullable=True)
    folder      = relationship("Folder", back_populates="tasks")


class ChatHistory(Base):
    __tablename__ = "chat_history"
    __table_args__ = (
        Index("ix_chat_history_scope", "user_id", "folder_id", "session_id", "id"),
    )
    id            = Column(Integer, primary_key=True, index=True)
    user_id       = Column(Integer, ForeignKey("users.id"), nullable=False)
    folder_id     = Column(Integer, ForeignKey("folders.id"), nullable=True)
    session_id    = Column(String(64), nullable=False, index=True)
    session_title = Column(String(200), nullable=True)   # first user message as heading
    role          = Column(String(10), nullable=False)
    text          = Column(Text, nullable=False)
    intent        = Column(String(50), nullable=True)
    sources       = Column(Integer, default=0)
    source_chunk_ids = Column(JSON, nullable=True)
    created_at    = Column(DateTime, default=datetime.utcnow)
    folder        = relationship("Folder", back_populates="history")
    feedback      = relationship("Feedback", back_populates="message", cascade="all, delete")


class ExternalResource(Base):
    __tablename__ = "external_resources"
    __table_args__ = (
        Index("ix_external_resources_scope", "folder_id"),
    )
    id          = Column(Integer, primary_key=True, index=True)
    provider    = Column(String(50), nullable=False) # e.g., 'google_drive'
    external_id = Column(String(255), nullable=False)
    name        = Column(String(255), nullable=False)
    mime_type   = Column(String(100), nullable=True)
    url         = Column(String(1000), nullable=True)
    folder_id   = Column(Integer, ForeignKey("folders.id"), nullable=False)
    created_at  = Column(DateTime, default=datetime.utcnow)
    folder      = relationship("Folder", back_populates="external_resources")

class Feedback(Base):
    __tablename__ = "feedback"
    __table_args__ = (
        Index("ix_feedback_scope", "message_id"),
    )
    id         = Column(Integer, primary_key=True, index=True)
    message_id = Column(Integer, ForeignKey("chat_history.id"), nullable=False)
    user_id    = Column(Integer, ForeignKey("users.id"), nullable=False)
    rating     = Column(String(10), nullable=False) # 'up' or 'down'
    created_at = Column(DateTime, default=datetime.utcnow)
    
    message    = relationship("ChatHistory", back_populates="feedback")
    user       = relationship("User")

class AuditLog(Base):
    __tablename__ = "audit_log"
    __table_args__ = (
        Index("ix_audit_log_scope", "user_id", "action", "created_at", "id"),
    )
    id               = Column(Integer, primary_key=True, index=True)
    user_id          = Column(Integer, ForeignKey("users.id"), nullable=False)
    folder_id        = Column(Integer, ForeignKey("folders.id"), nullable=True)
    action           = Column(String(50), nullable=False)
    target_type      = Column(String(50), nullable=False)
    target_id        = Column(Integer, nullable=False)
    payload_snapshot = Column(JSON, nullable=True)
    created_at       = Column(DateTime, default=datetime.utcnow)
    
    user   = relationship("User")
    folder = relationship("Folder")

def get_db():
    with SessionLocal() as db:
        try:
            yield db
        except Exception:
            db.rollback()
            raise


def create_tables():
    Base.metadata.create_all(bind=engine)

class Conversation(Base):
    __tablename__ = "conversations"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    folder_id = Column(Integer, ForeignKey("folders.id", ondelete="CASCADE"))
    session_id = Column(String(64), nullable=False)
    title = Column(String(200))
    first_id = Column(Integer, nullable=False)
    last_id = Column(Integer, nullable=False)
    turns = Column(Integer, nullable=False)
    summary = Column(Text)
    claim = Column(String(36))
    claimed_at = Column(DateTime)
    checkpoint = Column(Integer, nullable=False)
    __table_args__ = (
        Index("uq_chat_project", user_id, folder_id, session_id, unique=True),
        Index("uq_chat_global", user_id, session_id, unique=True,
              postgresql_where=folder_id.is_(None), sqlite_where=folder_id.is_(None)),
        Index("ix_chat_recent", user_id, folder_id, last_id),
        CheckConstraint("turns >= 0 AND checkpoint BETWEEN 0 AND turns", name="ck_chat_progress"),
    )


class AgentPlan(Base):
    __tablename__ = "agent_plans"
    id = Column(String(36), primary_key=True)
    owner = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    request_id = Column(String(36), nullable=False)
    scope = Column(Integer, ForeignKey("folders.id", ondelete="CASCADE"))
    target = Column(Integer, ForeignKey("folders.id", ondelete="CASCADE"))
    goal = Column(Text, nullable=False)
    steps = Column(JSON, nullable=False)
    receipts = Column(JSON, nullable=False, default=list)
    state = Column(String(12), nullable=False, default="preview")
    position = Column(Integer, nullable=False, default=0)
    failure = Column(String(200))
    pdf = deferred(Column(LargeBinary))
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    __table_args__ = (
        Index("uq_plan_request", owner, request_id, unique=True),
        Index("ix_plan_scope", owner, scope, created_at),
        CheckConstraint("position BETWEEN 0 AND 32", name="ck_plan_position"),
        CheckConstraint("state IN ('preview','running','failed','done','cancelled')", name="ck_plan_state"),
    )


class TaskSlot(Base):
    """Scheduled interval starts here and ends at the existing tasks.deadline (UTC)."""
    __tablename__ = "task_slots"
    task_id = Column(Integer, ForeignKey("tasks.id", ondelete="CASCADE"), primary_key=True)
    starts_at = Column(DateTime, nullable=False)
    zone = Column(String(64), nullable=False)
    kind = Column(String(12), nullable=False)
    remind_at = Column(DateTime)
    series = Column(String(36))
    __table_args__ = (
        Index("ix_slot_start", starts_at),
        Index("ix_slot_reminder", remind_at),
        CheckConstraint("kind IN ('task','study','milestone')", name="ck_slot_kind"),
        CheckConstraint("remind_at IS NULL OR remind_at <= starts_at", name="ck_slot_reminder"),
    )


Index("ix_tasks_deadline", Task.folder_id, Task.deadline)
