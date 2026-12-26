"""Reproducible offline evaluation. Semantic rank fixtures do not measure live embeddings."""
import asyncio
import json
import runpy
import sys
from functools import partial
from pathlib import Path
from types import SimpleNamespace as Obj
from unittest import TestCase
from unittest.mock import Mock, patch

from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.rag.grounding import Passage, answer_question, render, NO_EVIDENCE
from app.rag.retrieval import retrieve_passages

with patch("sqlalchemy.create_engine", return_value=create_engine("sqlite://")):
    from app.models import Base, ChatHistory, Folder, Resource, User
    from app.services.chat import events
    from app.agents.graph import run_graph


def response(content):
    return Obj(choices=[Obj(message=Obj(content=json.dumps(content), tool_calls=[]))])


CORPUS = {
    "a": ("CSRNet baseline density estimation", 4),
    "b": ("Stereo camera depth calibration", 8),
    "c": ("SQL transactions and rollback", 2),
    "d": ("Packet loss and routing tables", 7),
    "e": ("Gradient clipping controls exploding gradients", 5),
    "f": ("The validation score was 0.91", 9),
}
# Query, semantic candidates in rank order, expected chunk, expected page.
CASES = [
    ("CSRNet baseline", "bcd", "a", 4),
    ("depth calibration", "abd", "b", 8),
    ("SQL rollback", "dac", "c", 2),
    ("routing tables", "db", "d", 7),
    ("exploding gradients", "cbd", "e", 5),
    ("validation score", "ef", "f", 9),
    ("undo a database write", "cab", "c", 2),
    ("distance from two lenses", "bad", "b", 8),
]


class Corpus:
    def __init__(self, ranking):
        self.ranking = ranking

    def count(self):
        return len(CORPUS)

    def rows(self, keys):
        return dict(ids=list(keys), documents=[CORPUS[k][0] for k in keys],
                    metadatas=[dict(source="study.pdf", page=CORPUS[k][1], resource_id=1) for k in keys])

    def query(self, **kwargs):
        return {k: [v] for k, v in self.rows(self.ranking).items()}

    def get(self, where_document, **kwargs):
        terms = [c["$contains"] for c in where_document.get("$or", [where_document])]
        return self.rows([k for k, (text, _) in CORPUS.items() if any(t in text for t in terms)])


def benchmark():
    hits = pages = 0
    reciprocal = 0
    for query, ranking, target, page in CASES:
        found = retrieve_passages(Corpus(ranking), lambda _: [[0]], query, 3,
                                  where={"resource_id": {"$in": [1]}})
        keys = [p.key for p in found]
        if target in keys:
            hits += 1
            rank = keys.index(target)
            reciprocal += 1 / (rank + 1)
            payload = {"claims": [{"text": "Finding", "source": rank + 1, "quote": CORPUS[target][0]}]}
            answer, cited = render(json.dumps(payload), found)
            pages += cited[0].key == target and answer.endswith(f"[study.pdf, p. {page}]")
    n = len(CASES)
    baseline = [1 / (ranking.index(target) + 1) if target in ranking[:3] else 0
                for _, ranking, target, _ in CASES]
    return {"semantic_hit@3": sum(bool(score) for score in baseline)/n,
            "semantic_MRR@3": sum(baseline)/n, "queries": n, "hit@3": hits/n, "MRR@3": reciprocal/n, "citation_accuracy": pages/n}


class QualityTests(TestCase):
    def test_benchmark(self):
        scores = benchmark()
        self.assertGreater(scores["hit@3"], scores["semantic_hit@3"])
        self.assertGreater(scores["MRR@3"], scores["semantic_MRR@3"])
        self.assertEqual(scores["hit@3"], 1)
        self.assertGreaterEqual(scores["MRR@3"], .9)
        self.assertEqual(scores["citation_accuracy"], 1)

    def test_fenced_json_still_checks_quotes(self):
        from app.rag.grounding import render
        doc = Passage("a", "[notes, chunk 1]", "Reliable baseline")
        payload = '```json\n{"claims":[{"source":1,"quote":"Reliable baseline","text":"Finding"}]}\n```'
        self.assertEqual(render(payload, [doc])[1], [doc])
        with self.assertRaises(ValueError):
            render(payload.replace("Reliable", "Unsupported"), [doc])

    def test_invalid_citations_never_render(self):
        doc = Passage("a", "[notes, chunk 1]", "Reliable baseline")
        for change in [{"source": 0}, {"source": 2}, {"source": True}, {"quote": "Fabrication"},
                       {"text": "Fake [paper, p. 9]"}, {"extra": 9}]:
            claim = {"source": 1, "quote": doc.text, "text": "Bad claim", **change}
            model = Mock(return_value=response({"claims": [claim]}))
            result, citations = answer_question(model, [], "", [doc])
            self.assertFalse(citations)
            self.assertNotIn(claim["text"], result)

    def test_empty_skips_generation(self):
        model = Mock()
        self.assertEqual(answer_question(model, [], "", []), (NO_EVIDENCE, []))
        model.assert_not_called()

    def test_scope_and_duplicate_filter(self):
        store = Mock()
        store.count.return_value = 3
        store.query.return_value = dict(ids=[["x", "y", "z"]], documents=[["private", "same", " SAME "]],
            metadatas=[[{"resource_id": i} for i in [2, 1, 1]]])
        store.get.return_value = dict(ids=[], documents=[], metadatas=[])
        where = {"resource_id": {"$in": [1]}}
        passages = retrieve_passages(store, Mock(), "same", 3, where=where)
        self.assertEqual([p.key for p in passages], ["y"])
        for method in (store.query, store.get):
            self.assertEqual(method.call_args.kwargs["where"], where)

    def test_lexical_fallback_preserves_acronym_and_scope(self):
        store = Corpus("b")
        def unavailable(_):
            raise RuntimeError("offline")
        result = retrieve_passages(store, unavailable, "CSRNet", 1, where={"resource_id": {"$in": [1]}})
        self.assertEqual(result[0].key, "a")

    def test_chunk_progress(self):
        with patch.dict(sys.modules, {"app.rag.chroma_store": Mock()}):
            chunks = runpy.run_path(str(Path(__file__).resolve().parents[1] / "app/rag/indexer.py"))["_chunk_text"]
        with self.assertRaises(ValueError):
            chunks("text", 2, 2)
        pieces = chunks("A"*60 + "\n\n" + "B"*85, 100, 10)
        self.assertEqual(pieces[0], "A"*60)
        self.assertTrue(pieces[-1].endswith("B"*85))

    def test_stream_persists_only_cited_active_chunks(self):
        engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
        self.addCleanup(engine.dispose)
        Base.metadata.create_all(engine)
        with Session(engine) as db:
            db.add_all([User(id=1, email="a@example.org", username="A"), Folder(id=1, user_id=1, name="P"),
                        Folder(id=2, user_id=2, name="Other")])
            for key in range(1, 5):
                db.add(Resource(id=key, filename="file", filepath="path", folder_id=2 if key == 3 else 1,
                                indexed=key != 2))
            db.flush()
            db.get(Resource, 4).deleted_at = db.get(Resource, 4).uploaded_at
            db.commit()
        providers = Mock()
        providers.complete.side_effect = [response({"intent": "rag"}), response({"claims": [
            {"text": "The score was 0.91.", "quote": CORPUS["f"][0], "source": 2}]})]
        providers.retrieve.return_value = [Passage("a", "[p, p. 4]", CORPUS["a"][0]),
                                           Passage("f", "[p, p. 9]", CORPUS["f"][0])]
        async def run():
            stream = events(engine, partial(run_graph, providers=providers),
                            dict(id=1, username="A", unique_id="u"), 1,
                            Obj(session_id="session", message="What was the score?"), Mock())
            return [event async for event in stream]
        result = asyncio.run(run())[-1]
        self.assertTrue(result["saved"])
        self.assertEqual(result["sources_used"], 1)
        self.assertEqual(providers.retrieve.call_args.args[2], [1])
        self.assertEqual(providers.complete.call_count, 2)
        with Session(engine) as db:
            reply = db.query(ChatHistory).filter_by(role="assistant").one()
            self.assertEqual(reply.source_chunk_ids, ["f"])
            self.assertEqual(reply.text, "The score was 0.91. [p, p. 9]")


if __name__ == "__main__":
    print(json.dumps(benchmark(), indent=2))
