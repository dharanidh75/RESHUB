"""
ResHub LangGraph Backend — agents/memory.py
==========================================
Handles chatbot memory per user using dynamic directories,
soul files, conversational buffers, topic-drift early distillation,
scheduled distillation, and hybrid (BM25 + Semantic) retrieval.
"""

import os
import json
import numpy as np
from dotenv import load_dotenv
from rank_bm25 import BM25Okapi
import chromadb
from agents.prompts import MEMORY_DISTILL_PROMPT

load_dotenv()

# Constants
TOP_K = 3
BM25_THRESHOLD = 0.5
SEMANTIC_THRESHOLD = 0.25

# Base directory for user memory folders
BASE_USERS_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "users"))
os.makedirs(BASE_USERS_DIR, exist_ok=True)

# Shared embedding model instance
_embedder = None
def get_embedder():
    global _embedder
    if _embedder is None:
        from sentence_transformers import SentenceTransformer
        _embedder = SentenceTransformer("all-MiniLM-L6-v2")
    return _embedder

# Shared memory ChromaDB client
_chroma_memory = None
def get_chroma_memory_client():
    global _chroma_memory
    if _chroma_memory is None:
        db_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "chroma_memory_db"))
        _chroma_memory = chromadb.PersistentClient(path=db_path)
    return _chroma_memory


class UserMemory:
    def __init__(self, user_unique_id: str, groq_client=None, model_name: str = "llama-3.1-8b-instant"):
        self.user_id = user_unique_id
        if not groq_client:
            from groq import Groq
            self.groq_client = Groq(api_key=os.getenv("GROQ_API_KEY"))
        else:
            self.groq_client = groq_client
        self.model_name = model_name
        
        # User-specific directory
        self.user_dir = os.path.join(BASE_USERS_DIR, self.user_id)
        os.makedirs(self.user_dir, exist_ok=True)
        
        self.soul_file = os.path.join(self.user_dir, "soul.txt")
        self.buffer_file = os.path.join(self.user_dir, "buffer.json")
        
        # Create soul file if not exists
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

    def save_buffer(self, buf: list):
        with open(self.buffer_file, "w", encoding="utf-8") as f:
            json.dump(buf, f)

    def load_buffer(self) -> list:
        if os.path.exists(self.buffer_file):
            try:
                with open(self.buffer_file, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                return []
        return []

    def embed(self, texts: list[str]) -> list[list[float]]:
        embedder = get_embedder()
        return embedder.encode(texts, normalize_embeddings=True).tolist()

    def distill(self, turns: list[dict]) -> str:
        if not turns:
            return ""
        formatted = "\n".join([f"{t['role'].upper()}: {t['content']}" for t in turns])
        prompt = MEMORY_DISTILL_PROMPT.format(formatted=formatted)

        res = self.groq_client.chat.completions.create(
            model=self.model_name,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=300,
            temperature=0.2
        )
        return res.choices[0].message.content.strip()

    def run_distillation(self, buf: list, turn_range: str, reason: str = "scheduled"):
        if not buf:
            return
        print(f"\n[Memory] Distilling ({reason})...")
        summary = self.distill(buf)
        self.append_soul(summary, turn_range)
        self.sync_vector_store()
        print(f"[Memory] Soul file updated ✓")

    def detect_topic_drift(self, buf: list, new_message: str, threshold: float = 0.25) -> bool:
        if len(buf) < 4:
            return False
        buf_text = " ".join([t["content"] for t in buf[-4:]])
        vecs = self.embed([buf_text, new_message])
        v1, v2 = np.array(vecs[0]), np.array(vecs[1])
        similarity = float(np.dot(v1, v2))
        if similarity < threshold:
            print(f"\n[Memory] Topic drift detected (similarity={similarity:.2f}) — triggering early distillation...")
            return True
        return False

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
        if self.collection.count() > 0:
            results = self.collection.query(
                query_embeddings=[q_vec],
                n_results=min(TOP_K, self.collection.count()),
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

    def clear_memory(self):
        with open(self.soul_file, "w", encoding="utf-8") as f:
            f.write(f"# Soul File — {self.user_id}\n\n")
        self.save_buffer([])
        try:
            get_chroma_memory_client().delete_collection(f"user_mem_{self.user_id}")
        except Exception:
            pass
        self.collection = get_chroma_memory_client().get_or_create_collection(
            f"user_mem_{self.user_id}",
            metadata={"hnsw:space": "cosine"}
        )
