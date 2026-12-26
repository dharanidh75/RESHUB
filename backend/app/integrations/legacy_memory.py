"""Legacy unscoped vectors are retained for account cleanup only."""
from functools import cache

import chromadb
from app.core.settings import MEMORY_PATH


@cache
def get_chroma_memory_client():
    return chromadb.PersistentClient(path=str(MEMORY_PATH))
