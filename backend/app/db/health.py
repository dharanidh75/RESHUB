"""Database checks for release startup and traffic readiness."""
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from app.core.settings import BASE


def require_head(engine):
    scripts = ScriptDirectory.from_config(Config(str(BASE / "alembic.ini")))
    with engine.connect() as connection:
        if set(MigrationContext.configure(connection).get_current_heads()) != set(scripts.get_heads()):
            raise RuntimeError("Run python -m scripts.prepare_db before serving traffic")


def ping(engine):
    with engine.connect() as connection:
        connection.exec_driver_sql("SELECT 1")
