import unittest
from datetime import datetime
from unittest.mock import patch

from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session

# Avoid opening a production connection during model import.
with patch("sqlalchemy.create_engine", return_value=create_engine("sqlite://")):
    from app.models import Base, ChatHistory, Folder, Note, Resource, Task
    from app.repositories.folder import find_folder, folder_stats


class FolderTests(unittest.TestCase):
    def setUp(self):
        engine = create_engine("sqlite://")
        self.addCleanup(engine.dispose)
        Base.metadata.create_all(engine)
        self.db = Session(engine)
        self.addCleanup(self.db.close)
        self.db.add_all([
            Folder(id=1, name="Test", user_id=7),
            Folder(id=2, name="Deleted", user_id=7, deleted_at=datetime.now()),
            Folder(id=3, name="Empty", user_id=7),
            Task(folder_id=1, text="Done", completed=True),
            Task(folder_id=1, text="Pending"),
            Task(folder_id=1, text="Removed", deleted_at=datetime.now()),
            Resource(folder_id=1, filename="a", filepath="a"),
            Note(folder_id=1), Note(folder_id=1),
            ChatHistory(folder_id=1, user_id=7, role="user", text="hi", session_id="a"),
        ])
        self.db.commit()
        self.calls = []
        event.listen(engine, "before_cursor_execute", lambda *args: self.calls.append(args[2]))

    def test_counts_in_one_statement(self):
        stats = folder_stats(self.db, 1, 7)
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(stats, dict(folder_id=1, folder_name="Test", resources=1,
                                    notes=2, tasks_total=2, tasks_completed=1,
                                    tasks_pending=1, chat_messages=1))

    def test_scope(self):
        for lookup in (find_folder, folder_stats):
            self.assertIsNone(lookup(self.db, 1, 8))
            self.assertIsNone(lookup(self.db, 2, 7))
            self.assertIsNone(lookup(self.db, 99, 7))

    def test_empty(self):
        self.assertEqual(folder_stats(self.db, 3, 7)["tasks_pending"], 0)
