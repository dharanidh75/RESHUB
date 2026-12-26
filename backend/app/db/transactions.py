from contextlib import contextmanager
from sqlalchemy.orm import Session


@contextmanager
def transaction(db: Session):
    """Finish the session transaction, including any earlier authorization read."""
    try:
        yield
        db.commit()
    except Exception:
        db.rollback()
        raise
