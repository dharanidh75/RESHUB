import runpy
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import Mock, patch

from index_jobs import enqueue_restore, index_resource


class IndexTests(unittest.TestCase):
    def test_folder_restore(self):
        db, tasks = Mock(), Mock()
        rows = [SimpleNamespace(id=i, indexed=True) for i in (1, 2)]
        db.query.return_value.filter_by.return_value.all.return_value = rows
        with patch.dict(sys.modules, database=Mock()):
            enqueue_restore(db, tasks, SimpleNamespace(id=5), "folder")
        self.assertEqual(tasks.add_task.call_count, 2)
        for row in rows:
            self.assertFalse(row.indexed)
            tasks.add_task.assert_any_call(index_resource, row.id)

    def test_single_restore(self):
        tasks = Mock()
        row = SimpleNamespace(id=12, indexed=True)
        with patch.dict(sys.modules, database=Mock()):
            enqueue_restore(None, tasks, row, "resource")
        self.assertFalse(row.indexed)
        tasks.add_task.assert_called_once_with(index_resource, 12)

    def test_empty_and_repeat(self):
        store = Mock()
        with patch.dict(sys.modules, {"rag.chroma_store": store}):
            index = runpy.run_path(str(Path(__file__).resolve().parents[1] / "rag/indexer.py"))["index_file"]
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "sample.txt"
            path.write_text(" ")
            with self.assertRaises(ValueError):
                index(str(path), 1, 7)
            store.add_documents.assert_not_called()
            path.write_text("a" * 600)
            for _ in range(2):
                self.assertTrue(index(str(path), 1, 7))
            first, second = store.add_documents.call_args_list
            self.assertEqual(first, second)
            self.assertEqual(first.args[-1], ["r7_c0", "r7_c1"])

    def test_partial_vector_write_is_cleaned_by_resource(self):
        with patch.dict(sys.modules, chromadb=Mock()):
            store = runpy.run_path(str(Path(__file__).resolve().parents[1] / "rag/chroma_store.py"))
        collection = Mock()
        collection.upsert.side_effect = [None, RuntimeError]
        with patch.dict(store["add_documents"].__globals__, get_collection=lambda _: collection):
            with self.assertRaises(RuntimeError):
                store["add_documents"](1, ["text"] * 129, [{"resource_id": 7}] * 129,
                                       [str(i) for i in range(129)])
        self.assertEqual(collection.upsert.call_count, 2)
        self.assertEqual(collection.delete.call_count, 2)
        collection.delete.assert_called_with(where={"resource_id": 7})
