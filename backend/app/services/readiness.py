"""Read-only dependency checks shared by startup and readiness."""
from pathlib import Path
import logging
import os

logger = logging.getLogger(__name__)


class Readiness:
    def __init__(self, engine, client, paths: tuple[Path, ...]):
        self.engine, self.client, self.paths = engine, client, paths

    def ready(self) -> bool:
        stage = "database"
        try:
            with self.engine.connect() as connection:
                connection.exec_driver_sql("SELECT 1")
            stage = "vectors"
            self.client().heartbeat()
            stage = "storage"
            if any(not p.is_dir() or not os.access(p, os.R_OK | os.W_OK | os.X_OK)
                   for p in self.paths):
                raise OSError()
        except Exception as exc:
            logger.error("readiness_failed stage=%s error=%s", stage, type(exc).__name__)
            return False
        return True
