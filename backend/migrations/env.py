"""Migrations run explicitly. The application never runs upgrades on startup."""
from alembic import context
from sqlalchemy import create_engine
from sqlalchemy.pool import NullPool
from app.core.settings import DATABASE_URL

if not DATABASE_URL:
    raise RuntimeError("Set DATABASE_URL before running migrations")

engine = create_engine(DATABASE_URL, poolclass=NullPool,
                       connect_args={"sslmode": "require"} if DATABASE_URL.startswith("postgres") else {})
with engine.connect() as connection:
    context.configure(connection=connection)
    with context.begin_transaction():
        context.run_migrations()
