import os
import base64
import json
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.sessions import SessionMiddleware
from database import create_tables
from routers import auth_router, folders, resources, notes, tasks, chat, history
from routers import document, drive_router
import firebase_admin
from firebase_admin import credentials

app = FastAPI(title="ResHub API", version="3.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "https://reshub-git-main-code-x3.vercel.app",
        "https://reshub-6gif1888r-code-x3.vercel.app",
        "https://reshub-2q2wlxptp-code-x3.vercel.app/",  # keep old one too just in case
        "https://reshub-seven.vercel.app",  # keep old one too just in case
        "http://localhost:5173",
        "http://localhost:5174",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# SessionMiddleware — required by Authlib for OAuth state storage
app.add_middleware(
    SessionMiddleware,
    secret_key=os.getenv("SECRET_KEY", "changeme"),
)


@app.get("/ping")
def ping():
    return {"status": "alive"}

@app.on_event("startup")
async def startup():
    create_tables()
    print("✅ DB tables ready")

    # Firebase Admin Initialization
    try:
        firebase_cert_path = os.getenv("FIREBASE_SERVICE_ACCOUNT_PATH")
        firebase_cert_b64 = os.getenv("FIREBASE_SERVICE_ACCOUNT_B64")
        if firebase_cert_path and os.path.exists(firebase_cert_path):
            cred = credentials.Certificate(firebase_cert_path)
            firebase_admin.initialize_app(cred)
            print("✅ Firebase Admin initialized (from path)")
        elif firebase_cert_b64:
            cert_json = json.loads(base64.b64decode(firebase_cert_b64).decode("utf-8"))
            cred = credentials.Certificate(cert_json)
            firebase_admin.initialize_app(cred)
            print("✅ Firebase Admin initialized (from base64 env)")
        else:
            # Fallback to default credentials (works in some cloud environments)
            try:
                firebase_admin.initialize_app()
                print("✅ Firebase Admin initialized (default credentials)")
            except Exception as e:
                print(f"⚠️ Warning: Could not initialize Firebase Admin automatically: {e}")
    except ValueError:
        print("✅ Firebase Admin already initialized.")
    except Exception as e:
        print(f"❌ Firebase Admin initialization failed: {e}")

    # Safe migrations
    try:
        from database import engine
        with engine.connect() as conn:
            # Existing bio migration
            try:
                conn.execute(__import__("sqlalchemy").text(
                    "ALTER TABLE chat_history MODIFY COLUMN folder_id INT NULL"
                ))
                conn.commit()
                print("✅ Migrated: chat_history.folder_id nullable")
            except Exception:
                conn.rollback()

            # 🚀 NEW: Add session_id to chat_history
            try:
                conn.execute(__import__("sqlalchemy").text("ALTER TABLE chat_history ADD COLUMN session_id VARCHAR(255)"))
                conn.commit()
                print("✅ Migrated: chat_history.session_id added")
            except Exception:
                conn.rollback()

            # 🚀 NEW: Add unique_id to users
            try:
                conn.execute(__import__("sqlalchemy").text("ALTER TABLE users ADD COLUMN unique_id VARCHAR(100) UNIQUE NULL"))
                conn.commit()
                print("✅ Migrated: users.unique_id added")
            except Exception:
                conn.rollback()

            # 🚀 NEW: Add is_archived to folders
            try:
                conn.execute(__import__("sqlalchemy").text("ALTER TABLE folders ADD COLUMN is_archived BOOLEAN NOT NULL DEFAULT FALSE"))
                conn.commit()
                print("✅ Migrated: folders.is_archived added")
            except Exception:
                conn.rollback()

            # 🚀 NEW: Add firebase_uid to users
            try:
                conn.execute(__import__("sqlalchemy").text("ALTER TABLE users ADD COLUMN firebase_uid VARCHAR(255) UNIQUE"))
                conn.commit()
                print("✅ Migrated: users.firebase_uid added")
            except Exception as e:
                conn.rollback()
                print(f"Migration firebase_uid skipped or failed: {e}")

            # 🚀 NEW: Make hashed_pw nullable (MySQL syntax)
            try:
                conn.execute(__import__("sqlalchemy").text("ALTER TABLE users MODIFY hashed_pw VARCHAR(255) NULL"))
                conn.commit()
                print("✅ Migrated: users.hashed_pw nullable (MySQL)")
            except Exception:
                conn.rollback()

            # 🚀 NEW: Make hashed_pw nullable (PostgreSQL syntax)
            try:
                conn.execute(__import__("sqlalchemy").text("ALTER TABLE users ALTER COLUMN hashed_pw DROP NOT NULL"))
                conn.commit()
                print("✅ Migrated: users.hashed_pw nullable (PostgreSQL)")
            except Exception:
                conn.rollback()

            # Backfill existing users with unique_ids
            try:
                import uuid
                res = conn.execute(__import__("sqlalchemy").text("SELECT id FROM users WHERE unique_id IS NULL")).fetchall()
                for row in res:
                    uid = row[0]
                    new_uuid = str(uuid.uuid4())
                    conn.execute(__import__("sqlalchemy").text("UPDATE users SET unique_id = :uuid WHERE id = :id"), {"uuid": new_uuid, "id": uid})
                conn.commit()
                if res:
                    print(f"✅ Backfilled {len(res)} users with unique_id")
            except Exception as e:
                conn.rollback()
                print(f"⚠️ Error backfilling unique_ids: {e}")
    except Exception as e:
        print(f"Migration runner encountered an error: {e}")



    print("⏳ Connecting ChromaDB...")
    from rag.chroma_store import _get_client
    _get_client().heartbeat()
    print("✅ ChromaDB ready")

    print("⏳ Compiling agent graph...")
    from agents.graph import agent_graph  # noqa — triggers build_graph() via lru_cache
    print("✅ Agent graph ready")

    print("🚀 ResHub API fully warmed up!")


app.include_router(auth_router.router)
app.include_router(folders.router)
app.include_router(resources.router)
app.include_router(notes.router)
app.include_router(tasks.router)
app.include_router(chat.router)
app.include_router(history.router)
app.include_router(document.router)
app.include_router(drive_router.router)


@app.get("/")
def root():
    return {"message": "ResHub API running 🚀"}