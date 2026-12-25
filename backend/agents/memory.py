"""Per-user memory, distillation and hybrid retrieval."""
from functools import cache
import os
import logging
from settings import MEMORY_PATH, USERS_PATH

from settings import MODEL
from providers import completion
from rank_bm25 import BM25Okapi
import chromadb
from agents.prompts import MEMORY_DISTILL_PROMPT



# Constants
TOP_K = 3
BM25_THRESHOLD = 0.5
SEMANTIC_THRESHOLD = 0.25

@cache
def get_embedder():
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer("all-MiniLM-L6-v2")


@cache
def get_chroma_memory_client():
    return chromadb.PersistentClient(path=str(MEMORY_PATH))


class UserMemory:
    def __init__(self, user_unique_id: str, complete=completion, model_name: str = MODEL):
        self.user_id = user_unique_id
        self.complete = complete
        self.model_name = model_name
        
        # User-specific directory
        self.user_dir = os.path.join(USERS_PATH, self.user_id)
        os.makedirs(self.user_dir, exist_ok=True)
        
        self.soul_file = os.path.join(self.user_dir, "soul.txt")
        if not os.path.exists(self.soul_file):
            with open(self.soul_file, "w", encoding="utf-8") as f:
                f.write(f"# Soul File — {self.user_id}\n\n")

        # Chroma collection for this user's memory
        chroma_client = get_chroma_memory_client()
        self.collection = chroma_client.get_or_create_collection(
            f"user_mem_{self.user_id}",
            metadata={"hnsw:space": "cosine"}
        )

    def read_soul(self) -> str:
        with open(self.soul_file, "r", encoding="utf-8") as f:
            return f.read()

    def append_soul(self, summary: str, turn_range: str):
        with open(self.soul_file, "a", encoding="utf-8") as f:
            f.write(f"[Turns {turn_range}]\n{summary}\n\n")

    def get_chunks(self) -> list[str]:
        content = self.read_soul()
        blocks = content.strip().split("\n\n")
        return [b.strip() for b in blocks if b.strip() and not b.startswith("#")]

    def embed(self, texts: list[str]) -> list[list[float]]:
        embedder = get_embedder()
        return embedder.encode(texts, normalize_embeddings=True).tolist()

    def distill(self, turns: list[dict]) -> str:
        if not turns:
            return ""
        formatted = "\n".join([f"{t['role'].upper()}: {t['content']}" for t in turns])
        prompt = MEMORY_DISTILL_PROMPT.format(formatted=formatted)

        res = self.complete(
            model=self.model_name,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=300,
            temperature=0.2
        )
        return res.choices[0].message.content.strip()

    def run_distillation(self, buf: list, turn_range: str, reason: str = "scheduled"):
        if not buf:
            return
        logging.info("memory_distillation_start")
        summary = self.distill(buf)
        self.append_soul(summary, turn_range)
        self.sync_vector_store()
        logging.info("memory_distillation_complete")

    def hybrid_retrieve(self, query: str) -> str:
        chunks = self.get_chunks()
        if not chunks:
            return ""

        # BM25
        bm25 = BM25Okapi([c.lower().split() for c in chunks])
        bm25_scores = bm25.get_scores(query.lower().split())
        bm25_top = [
            chunks[i] for i in sorted(range(len(bm25_scores)), key=lambda i: bm25_scores[i], reverse=True)[:TOP_K]
            if bm25_scores[i] >= BM25_THRESHOLD
        ]

        # Semantic
        q_vec = self.embed([query])[0]
        sem_top = []
        count = self.collection.count()
        if count > 0:
            results = self.collection.query(
                query_embeddings=[q_vec],
                n_results=min(TOP_K, count),
                include=["documents", "distances"]
            )
            if results["documents"]:
                for doc, dist in zip(results["documents"][0], results["distances"][0]):
                    if (1 - dist) >= SEMANTIC_THRESHOLD:
                        sem_top.append(doc)

        seen, merged = set(), []
        for chunk in bm25_top + sem_top:
            if chunk not in seen:
                seen.add(chunk)
                merged.append(chunk)

        return "\n\n".join(merged[:TOP_K * 2])

    def sync_vector_store(self):
        chunks = self.get_chunks()
        if not chunks:
            return
        embeddings = self.embed(chunks)
        ids = [f"{self.user_id}_chunk_{i}" for i in range(len(chunks))]
        self.collection.upsert(ids=ids, documents=chunks, embeddings=embeddings)
