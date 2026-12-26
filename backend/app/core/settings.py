"""Application defaults. Keep credentials out of logs and object representations."""
import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()
BASE = Path(__file__).resolve().parents[2]
UPLOAD_ROOT = Path(os.getenv("UPLOADS_DIR", "./uploads"))
PROFILE_ROOT = Path(os.getenv("UPLOADS_DIR", "./data/uploads")) / "profiles"
MAX_UPLOAD = 10 * 1024 * 1024
MAX_AVATAR = 5 * 1024 * 1024
DATABASE_URL = os.getenv("DATABASE_URL")
MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")
CHROMA_PATH = Path(os.getenv("CHROMA_PATH", BASE / "chroma_data"))
MEMORY_PATH = Path(os.getenv("MEMORY_PATH", BASE / "chroma_memory_db"))
USERS_PATH = Path(os.getenv("USERS_PATH", BASE / "users"))
DEFAULT_ORIGINS = (
    "https://reshub-git-main-code-x3.vercel.app",
    "https://reshub-6gif1888r-code-x3.vercel.app",
    "https://reshub-2q2wlxptp-code-x3.vercel.app",
    "https://reshub-seven.vercel.app",
    "http://localhost:5173", "http://localhost:5174",
)
ORIGINS = [v.strip().rstrip("/") for v in os.getenv("CORS_ORIGINS", ",".join(DEFAULT_ORIGINS)).split(",")
           if v.strip() and v.strip() != "*"]
FIREBASE_PATH = os.getenv("FIREBASE_SERVICE_ACCOUNT_PATH")
FIREBASE_B64 = os.getenv("FIREBASE_SERVICE_ACCOUNT_B64")
GROQ_KEY = os.getenv("GROQ_API_KEY")
CHROMA_KEY = os.getenv("CHROMA_API_KEY")
CHROMA_TENANT = os.getenv("CHROMA_TENANT")
CHROMA_DATABASE = os.getenv("CHROMA_DATABASE")

RAG_TOP_K = 5
RAG_CHUNK_SIZE = 500
RAG_OVERLAP = 50
RAG_CONTEXT_BYTES = 6000

ENVIRONMENT = os.getenv("RESHUB_ENV", "development")
if ENVIRONMENT not in ("development", "production"):
    raise RuntimeError("RESHUB_ENV must be development or production")
PRODUCTION = ENVIRONMENT == "production"


def validate_production():
    from urllib.parse import urlsplit
    if not PRODUCTION:
        return
    if not DATABASE_URL or not DATABASE_URL.startswith(("postgresql://", "postgresql+psycopg2://")):
        raise RuntimeError("Production requires PostgreSQL")
    if not os.getenv("CORS_ORIGINS") or not ORIGINS:
        raise RuntimeError("Set explicit CORS_ORIGINS")
    for origin in ORIGINS:
        url = urlsplit(origin)
        if (url.scheme != "https" or not url.hostname or url.username is not None
                or url.path or url.query or url.fragment or "*" in origin):
            raise RuntimeError("Expected HTTPS origins without paths or credentials")
    if not GROQ_KEY or not (FIREBASE_PATH or FIREBASE_B64 or os.getenv("GOOGLE_APPLICATION_CREDENTIALS")):
        raise RuntimeError("Configure Groq and Firebase credentials")
    if CHROMA_KEY and not (CHROMA_TENANT and CHROMA_DATABASE):
        raise RuntimeError("Configure the Chroma tenant and database")
