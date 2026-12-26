"""Startup checks. Never attempt to alter an existing schema here."""
import base64
import json
import logging

import firebase_admin
from firebase_admin import credentials
from sqlalchemy import inspect
from app.core import settings

logger = logging.getLogger(__name__)


def initialize_identity():
    try:
        firebase_admin.get_app()
    except ValueError:
        if settings.FIREBASE_PATH:
            credential = credentials.Certificate(settings.FIREBASE_PATH)
        elif settings.FIREBASE_B64:
            credential = credentials.Certificate(json.loads(base64.b64decode(settings.FIREBASE_B64)))
        else:
            credential = None
        firebase_admin.initialize_app(credential)


def check_schema(engine, metadata):
    inspector = inspect(engine)
    tables = set(inspector.get_table_names())
    missing = []
    for table in metadata.sorted_tables:
        if table.name not in tables:
            missing.append(table.name)
            continue
        existing = {column["name"] for column in inspector.get_columns(table.name)}
        missing.extend(f"{table.name}.{key}" for key in table.columns.keys() if key not in existing)
    if missing:
        raise RuntimeError("Database upgrade required before startup: " + ", ".join(missing))


def initialize():
    from app.models import Base
    from app.db.session import engine, create_tables
    from app.rag.chroma_store import _get_client
    from app.services.readiness import Readiness
    settings.validate_production()
    initialize_identity()
    if not set(inspect(engine).get_table_names()).intersection(Base.metadata.tables):
        if settings.PRODUCTION:
            raise RuntimeError("Run python -m scripts.prepare_db first")
        create_tables()
    check_schema(engine, Base.metadata)
    if settings.PRODUCTION:
        from app.db.health import require_head
        require_head(engine)
    paths = (settings.UPLOAD_ROOT, settings.PROFILE_ROOT, settings.USERS_PATH, settings.MEMORY_PATH)
    for path in paths:
        path.mkdir(parents=True, exist_ok=True)
    probe = Readiness(engine, _get_client, paths)
    if not probe.ready():
        raise RuntimeError("Dependency unavailable")
    logger.info("startup_complete")
    return probe
