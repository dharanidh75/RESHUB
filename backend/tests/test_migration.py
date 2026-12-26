import os
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase


class MigrationTests(TestCase):
    def test_upgrade_preserves_data_and_pending_jobs_block_downgrade(self):
        with TemporaryDirectory() as root:
            path = Path(root) / "test.db"
            def migrate(*args):
                return subprocess.run([sys.executable, "-B", "-m", "alembic", *args],
                                      cwd=Path(__file__).resolve().parents[1],
                                      env={**os.environ, "DATABASE_URL": f"sqlite:///{path}"},
                                      text=True, capture_output=True, timeout=30)
            db = sqlite3.connect(path)
            try:
                db.executescript("CREATE TABLE users(id INTEGER PRIMARY KEY); INSERT INTO users VALUES(7);")
                result = migrate("upgrade", "0001_deletion_intent")
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(db.execute("SELECT * FROM users").fetchall(), [(7, None)])
                db.executescript("UPDATE users SET deletion_requested_at=CURRENT_TIMESTAMP;")
                self.assertIn("Complete pending deletions", migrate("downgrade", "base").stderr)
                db.executescript("UPDATE users SET deletion_requested_at=NULL;")
                self.assertEqual(migrate("downgrade", "base").returncode, 0)
                self.assertEqual(db.execute("SELECT * FROM users").fetchall(), [(7,)])
            finally:
                db.close()

    def test_storage_round_trip_and_indexes(self):
        from sqlalchemy import create_engine
        from unittest.mock import patch
        with patch("sqlalchemy.create_engine", return_value=create_engine("sqlite://")):
            from app.models import Base
        with TemporaryDirectory() as root:
            url = f"sqlite:///{Path(root) / 'storage.db'}"
            engine = create_engine(url)
            Base.metadata.create_all(engine)
            self.addCleanup(engine.dispose)

            def migrate(*args):
                result = subprocess.run([sys.executable, "-B", "-m", "alembic", *args],
                                        cwd=Path(__file__).resolve().parents[1],
                                        env={**os.environ, "DATABASE_URL": url},
                                        text=True, capture_output=True, timeout=30)
                self.assertEqual(result.returncode, 0, result.stderr)

            migrate("upgrade", "head")
            migrate("downgrade", "0001_deletion_intent")
            with engine.begin() as db:
                db.exec_driver_sql("INSERT INTO resources(filename, filepath, folder_id) "
                                   "VALUES ('a','legacy',1),('b','legacy2',1)")
            migrate("upgrade", "head")
            with engine.begin() as db:
                self.assertEqual(db.exec_driver_sql(
                    "SELECT filepath, content_sha256 FROM resources ORDER BY id").all(),
                    [("legacy", None), ("legacy2", None)])
                plan = db.exec_driver_sql("EXPLAIN QUERY PLAN SELECT id FROM resources WHERE "
                                          "folder_id=1 AND deleted_at IS NULL AND id>0 ORDER BY id LIMIT 10")
                self.assertIn("ix_resources_scope", str(plan.all()))
                from sqlalchemy.exc import IntegrityError
                with self.assertRaises(IntegrityError):
                    db.exec_driver_sql("UPDATE resources SET content_sha256='short' WHERE id=1")
                with self.assertRaises(IntegrityError):
                    db.exec_driver_sql("UPDATE resources SET content_sha256 = ?", ("a"*64,))
            engine.dispose()
