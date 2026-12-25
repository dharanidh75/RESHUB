"""Provider adapters. Import and open clients only for operations that need them."""
import logging
from functools import partial

from settings import GROQ_KEY, MODEL

logger = logging.getLogger(__name__)


def completion(**kwargs):
    from groq import Groq
    with Groq(api_key=GROQ_KEY, timeout=60, max_retries=1) as client:
        return client.chat.completions.create(**kwargs)


def collection_for(folder_id: int):
    from rag.chroma_store import get_collection
    return get_collection(folder_id)


class AssistantProviders:
    def complete(self, **kwargs):
        return completion(**kwargs)

    def collection(self, folder_id):
        return collection_for(folder_id)

    def retrieve(self, folder_id, message, ids):
        from rag.chroma_store import query_documents
        return query_documents(folder_id, message, 5, resource_ids=ids)

    def search(self, query):
        from duckduckgo_search import DDGS
        with DDGS(timeout=15) as search:
            return [f"**{r['title']}**: {r['body']}" for r in search.text(query, max_results=5)]

    def memory(self, key):
        from agents.memory import UserMemory
        return UserMemory(key, complete=self.complete)

    def distiller(self, key):
        return partial(self._distill, key)

    def _distill(self, key, *batch):
        try:
            self.memory(key).run_distillation(*batch)
        except Exception as exc:
            logger.error("memory_distillation_failed error=%s", type(exc).__name__)

    async def stream(self, messages):
        from groq import AsyncGroq
        async with AsyncGroq(api_key=GROQ_KEY, timeout=60, max_retries=1) as client:
            response = await client.chat.completions.create(
                model=MODEL, messages=messages, max_tokens=1024, stream=True)
            async for chunk in response:
                if chunk.choices and chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content
