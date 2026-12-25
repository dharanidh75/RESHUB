"""Bounded semantic and lexical candidates, reranked by query coverage."""
import re
import logging

STOP = set("what which where when why how the from with does this that and for about are was have document uploaded".split())


def terms(text):
    return {t for t in re.findall(r"\w+", text.casefold()) if len(t) > 2 and t not in STOP}


def label(meta):
    source = meta.get("source", "Document")
    if meta.get("page"):
        return f"[{source}, p. {meta['page']}]"
    return f"[{source}, chunk {meta.get('chunk', 0) + 1}]"


def retrieve(collection, embed, query, limit, *, where=None):
    count = collection.count()
    if not count or limit < 1:
        return []
    size = min(count, limit * 4)
    hits = {}
    keywords = terms(query)
    try:
        result = collection.query(where=where, query_embeddings=embed([query]), n_results=size,
                                  include=["documents", "metadatas"])
        for rank, (key, doc, meta) in enumerate(zip(result["ids"][0], result["documents"][0],
                                                     result["metadatas"][0])):
            hits[key] = (doc, meta or {}, 1 / (rank + 1))
    except Exception as exc:
        logging.warning("semantic_retrieval_failed error=%s", type(exc).__name__)
    if keywords and len(hits) < count:
        words = sorted(keywords, key=lambda t: (-len(t), t))[:3]
        variants = sorted({v for w in words for v in (w, w.upper(), w.title())})
        clauses = [{"$contains": v} for v in variants]
        try:
            result = collection.get(where=where, where_document={"$or": clauses} if len(clauses) > 1 else clauses[0],
                                    limit=size, include=["documents", "metadatas"])
            for key, doc, meta in zip(result["ids"], result["documents"], result["metadatas"]):
                hits.setdefault(key, (doc, meta or {}, 0))
        except Exception as exc:
            logging.warning("keyword_retrieval_failed error=%s", type(exc).__name__)

    def score(hit):
        doc, _, semantic = hit
        coverage = len(terms(doc) & keywords) / max(1, len(keywords))
        return 0.55 * coverage + 0.45 * semantic

    output = []
    seen = set()
    for doc, meta, _ in sorted(hits.values(), key=score, reverse=True):
        if doc.strip() and doc not in seen:
            output.append(f"{label(meta)} {doc}")
            seen.add(doc)
            if len(output) == limit:
                break
    return output
