from functools import cache
import chromadb

import logging
from app.core.settings import CHROMA_KEY, CHROMA_TENANT, CHROMA_DATABASE, CHROMA_PATH

@cache
def get_embedding_fn():
    from chromadb import Documents, EmbeddingFunction, Embeddings
    class FastEmbedFunction(EmbeddingFunction):
        def __init__(self, model_name="sentence-transformers/all-MiniLM-L6-v2"):
            from fastembed import TextEmbedding
            self.model = TextEmbedding(model_name=model_name)

        def __call__(self, input: Documents) -> Embeddings:
            # Preserve the float32 arrays expected by Chroma.
            return list(self.model.embed(input))

    return FastEmbedFunction()


@cache
def _get_client():
    api_key  = CHROMA_KEY
    tenant   = CHROMA_TENANT
    database = CHROMA_DATABASE

    if api_key:
        _client = chromadb.HttpClient(
            ssl=True,
            host="api.trychroma.com",
            tenant=tenant,
            database=database,
            headers={"x-chroma-token": api_key},
        )
        logging.info("chroma_cloud_connected")
    else:
        _client = chromadb.PersistentClient(path=str(CHROMA_PATH))
    return _client


def _collection_name(folder_id: int) -> str:
    return f"folder_{folder_id}"


def get_collection(folder_id: int):
    # Never silently switch to a different embedding space after a provider failure.
    return _get_client().get_or_create_collection(
        name=_collection_name(folder_id), embedding_function=get_embedding_fn())


def add_documents(folder_id: int, docs: list[str], metadatas: list[dict], ids: list[str]):
    collection = get_collection(folder_id)
    # SQL excludes pending rows. Replace only this resource, including stale tail chunks.
    scope = {"resource_id": metadatas[0]["resource_id"]}
    collection.delete(where=scope)
    try:
        for start in range(0, len(ids), 128):
            batch = slice(start, start + 128)
            collection.upsert(documents=docs[batch], metadatas=metadatas[batch], ids=ids[batch])
    except Exception:
        collection.delete(where=scope)
        raise
    logging.info("chunks_upserted count=%d", len(docs))


def query_passages(folder_id: int, query: str, n_results: int = 5, *, resource_ids):
    if not resource_ids:
        return []
    from app.rag.evidence import active_filter
    from app.rag.retrieval import retrieve_passages
    try:
        return retrieve_passages(get_collection(folder_id), lambda texts: get_embedding_fn()(texts),
                        query, n_results, where=active_filter(resource_ids))
    except Exception as exc:
        logging.error("retrieval_failed error=%s", type(exc).__name__)
        return []

def query_documents(folder_id: int, query: str, n_results: int = 5, *, resource_ids) -> list[str]:
    return [f"{p.label} {p.text}" for p in query_passages(
        folder_id, query, n_results, resource_ids=resource_ids)]
