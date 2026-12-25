import chromadb

import logging
from settings import CHROMA_KEY, CHROMA_TENANT, CHROMA_DATABASE, CHROMA_PATH

_embedding_fn = None

def get_embedding_fn():
    global _embedding_fn
    if _embedding_fn is None:
        from chromadb import Documents, EmbeddingFunction, Embeddings
        class FastEmbedFunction(EmbeddingFunction):
            def __init__(self, model_name="sentence-transformers/all-MiniLM-L6-v2"):
                from fastembed import TextEmbedding
                self.model = TextEmbedding(model_name=model_name)
            
            def __call__(self, input: Documents) -> Embeddings:
                embeddings = list(self.model.embed(input))
                return [list(e) for e in embeddings]
                
        _embedding_fn = FastEmbedFunction()
    return _embedding_fn

_client = None

def _get_client():
    global _client
    if _client is not None:
        return _client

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
    name = _collection_name(folder_id)
    try:
        return _get_client().get_or_create_collection(
            name=name,
            embedding_function=get_embedding_fn(),
        )
    except Exception as e:
        logging.warning("chroma_embedding_fallback error=%s", type(e).__name__)
        return _get_client().get_or_create_collection(name=name)


def add_documents(folder_id: int, docs: list[str], metadatas: list[dict], ids: list[str]):
    collection = get_collection(folder_id)
    collection.upsert(documents=docs, metadatas=metadatas, ids=ids)
    logging.info("chunks_upserted count=%d", len(docs))


def query_documents(folder_id: int, query: str, n_results: int = 5, *, resource_ids) -> list[str]:
    if not resource_ids:
        return []
    from rag.evidence import active_filter
    from rag.retrieval import retrieve
    try:
        return retrieve(get_collection(folder_id), lambda texts: get_embedding_fn()(texts),
                        query, n_results, where=active_filter(resource_ids))
    except Exception:
        logging.exception("Retrieval failed for folder %s", folder_id)
        return []
