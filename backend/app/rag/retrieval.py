"""Bounded semantic and lexical candidates, reranked by query coverage."""
import re
import logging
import unicodedata
from app.rag.grounding import Passage, normalized

STOP = set("what which where when why how the from with does this that and for about are was have document uploaded".split())


def terms(text):
    tokens = re.findall(r"[^\W_]+", unicodedata.normalize("NFKC", text).casefold())
    return {t for t in tokens if len(t) >= 2 and t not in STOP}


def label(meta):
    source = re.sub(r"[^\w .()-]", "_", str(meta.get("source") or "Document"))[:160]
    if meta.get("page"):
        return f"[{source}, p. {meta['page']}]"
    return f"[{source}, chunk {meta.get('chunk', 0) + 1}]"


def retrieve(collection, embed, query, limit, *, where=None):
    return [f"{p.label} {p.text}" for p in retrieve_passages(collection, embed, query, limit, where=where)]


def retrieve_passages(collection, embed, query, limit, *, where=None):
    if limit < 1 or not query.strip():
        return []
    count = collection.count()
    if not count:
        return []
    size = min(count, limit * 4)
    hits = {}
    allowed = set(where["resource_id"]["$in"]) if where else None

    def add(key, doc, meta, semantic):
        if not isinstance(doc, str) or not doc.strip() or not isinstance(meta, dict):
            return
        if allowed is not None and meta.get("resource_id") not in allowed:
            return
        hits.setdefault(key, (doc, meta, semantic))
    keywords = terms(query)
    try:
        result = collection.query(where=where, query_embeddings=embed([query]), n_results=size,
                                  include=["documents", "metadatas"])
        for rank, (key, doc, meta) in enumerate(zip(result["ids"][0], result["documents"][0],
                                                     result["metadatas"][0])):
            add(key, doc, meta, 1 / (rank + 1))
    except Exception as exc:
        logging.warning("semantic_retrieval_failed error=%s", type(exc).__name__)
    if keywords and len(hits) < count:
        words = sorted(keywords, key=lambda t: (-len(t), t))[:3]
        originals = {w for w in re.findall(r"[^\W_]+", query) if w.casefold() in words}
        variants = sorted(originals | {v for w in words for v in (w, w.upper(), w.title())})
        clauses = [{"$contains": v} for v in variants]
        try:
            result = collection.get(where=where, where_document={"$or": clauses} if len(clauses) > 1 else clauses[0],
                                    limit=size, include=["documents", "metadatas"])
            for key, doc, meta in zip(result["ids"], result["documents"], result["metadatas"]):
                add(key, doc, meta, 0)
        except Exception as exc:
            logging.warning("keyword_retrieval_failed error=%s", type(exc).__name__)

    def score(hit):
        doc, _, semantic = hit
        coverage = len(terms(doc) & keywords) / max(1, len(keywords))
        phrase = normalized(query).casefold() in normalized(doc).casefold()
        return 0.55 * coverage + 0.35 * semantic + 0.1 * phrase

    output = []
    seen = set()
    for key, (doc, meta, _) in sorted(hits.items(), key=lambda item: score(item[1]), reverse=True):
        fingerprint = normalized(doc).casefold()
        if fingerprint in seen:
            continue
        output.append(Passage(key, label(meta), doc.strip()))
        seen.add(fingerprint)
        if len(output) == limit:
            break
    return output
