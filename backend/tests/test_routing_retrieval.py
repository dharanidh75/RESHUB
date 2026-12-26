import runpy
import sys
from pathlib import Path
from types import SimpleNamespace as Obj
from unittest import TestCase
from unittest.mock import Mock, patch

from app.rag.retrieval import retrieve

ROOT = Path(__file__).resolve().parents[1]


class RoutingTests(TestCase):
    def setUp(self):
        self.client = Mock()
        from app.agents.classifier import classify_and_route
        self.route = lambda state: classify_and_route({**state, "providers": self.client})

    def classify(self, content="", calls=()):
        msg = Obj(content=content, tool_calls=calls)
        self.client.complete.return_value = Obj(choices=[Obj(message=msg)])
        return self.route(dict(user_message="question", folder_id=2,
                               messages=[dict(role="user", content="question")]))

    def test_greeting_skips_model(self):
        self.assertEqual(self.route({"user_message": "hello"})["intent"], "greeting")
        self.client.complete.assert_not_called()

    def test_intents(self):
        for intent in ("general", "search", "rag"):
            self.assertEqual(self.classify('{"intent":"' + intent + '"}')["intent"], intent)
        self.assertEqual(self.classify("invalid")["intent"], "rag")

    def test_strict_route_and_limits(self):
        for content in ('{"intent":"search","extra":"ignored"}', '{"intent":42}', '[]'):
            self.assertEqual(self.classify(content)["intent"], "rag")
        self.assertEqual(self.classify(calls=[Obj(function=Obj(
            name="create_folder", arguments='{"folder_name":"' + 'x'*201 + '"}'))])["intent"], "pending")

    def test_arguments(self):
        def call(args):
            return Obj(function=Obj(name="create_todo", arguments=args))
        for args in ("{", "[]", "{}", '{"todo_name":null}', '{"todo_name": 12}'):
            self.assertEqual(self.classify(calls=[call(args)])["intent"], "pending")
        task = call('{"todo_name":" Test "}')
        self.assertEqual(self.classify(calls=[task])["tool_args"], {"todo_name": "Test"})
        self.assertEqual(self.classify(calls=[task, task])["intent"], "pending")


class RetrievalTests(TestCase):
    def test_exact_keyword_recovers_missed_pdf(self):
        store = Mock()
        store.count.return_value = 12
        store.query.return_value = dict(ids=[["a"]], documents=[["Other text"]], metadatas=[[{}]])
        store.get.return_value = dict(ids=["b"], documents=["CSRNet baseline"],
                                      metadatas=[dict(source="paper.pdf", page=4)])
        self.assertEqual(retrieve(store, Mock(), "CSRNet baseline", 1),
                         ["[paper.pdf, p. 4] CSRNet baseline"])

    def test_pages(self):
        store = Mock()
        pages = [Obj(extract_text=lambda: ""), Obj(extract_text=lambda: "Second page")]
        with patch.dict(sys.modules, {"app.rag.chroma_store": store,
                                      "pypdf": Obj(PdfReader=lambda _: Obj(pages=pages))}):
            index = runpy.run_path(str(ROOT / "app/rag/indexer.py"))["index_file"]
            index("paper.pdf", 4, 6)
            self.assertEqual(store.add_documents.call_args.args[2][0]["page"], 2)

    def test_empty(self):
        store = Mock()
        store.count.return_value = 0
        embed = Mock()
        self.assertEqual(retrieve(store, embed, "question", 5), [])
        embed.assert_not_called()
