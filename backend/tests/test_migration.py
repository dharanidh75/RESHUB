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
                result = migrate("upgrade", "head")
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(db.execute("SELECT * FROM users").fetchall(), [(7, None)])
                db.executescript("UPDATE users SET deletion_requested_at=CURRENT_TIMESTAMP;")
                self.assertIn("Complete pending deletions", migrate("downgrade", "base").stderr)
                db.executescript("UPDATE users SET deletion_requested_at=NULL;")
                self.assertEqual(migrate("downgrade", "base").returncode, 0)
                self.assertEqual(db.execute("SELECT * FROM users").fetchall(), [(7,)])
            finally:
                db.close()
