"""Single release job. Bootstrap empty databases before existing Alembic revisions."""
from alembic import command
from alembic.config import Config
from sqlalchemy import inspect

from app.core.bootstrap import check_schema
from app.models import Base


def prepare(engine, config):
    tables = set(inspect(engine).get_table_names())
    if not tables.intersection(Base.metadata.tables):
        if "alembic_version" in tables:
            raise RuntimeError("Inspect existing migration state before initializing")
        Base.metadata.create_all(engine)
    command.upgrade(config, "head")
    check_schema(engine, Base.metadata)


if __name__ == "__main__":
    from app.core.settings import validate_production
    from app.db.session import engine
    validate_production()
    prepare(engine, Config("alembic.ini"))
