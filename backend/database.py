from sqlalchemy import create_engine, Column, Integer, String, Boolean, Text, DateTime, ForeignKey, JSON
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, relationship
from datetime import datetime
import os
from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")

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
    id          = Column(Integer, primary_key=True, index=True)
    filename    = Column(String(255), nullable=False)
    filepath    = Column(String(500), nullable=False)
    folder_id   = Column(Integer, ForeignKey("folders.id"), nullable=False)
    uploaded_at = Column(DateTime, default=datetime.utcnow)
    deleted_at  = Column(DateTime, nullable=True)
    indexed     = Column(Boolean, default=False)
    folder      = relationship("Folder", back_populates="resources")


class Note(Base):
    __tablename__ = "notes"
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
    id         = Column(Integer, primary_key=True, index=True)
    message_id = Column(Integer, ForeignKey("chat_history.id"), nullable=False)
    user_id    = Column(Integer, ForeignKey("users.id"), nullable=False)
    rating     = Column(String(10), nullable=False) # 'up' or 'down'
    created_at = Column(DateTime, default=datetime.utcnow)
    
    message    = relationship("ChatHistory", back_populates="feedback")
    user       = relationship("User")

class AuditLog(Base):
    __tablename__ = "audit_log"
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
    db = SessionLocal()
    try:
        yield db
    except Exception:
        try:
            db.rollback()
        except Exception:
            pass
        raise
    finally:
        try:
            db.close()
        except Exception:
            pass  # swallow connection-reset errors on close


def create_tables():
    Base.metadata.create_all(bind=engine)