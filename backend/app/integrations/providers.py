"""Provider adapters. Import and open clients only for operations that need them."""

from app.core.settings import GROQ_KEY, MODEL, RAG_TOP_K



def completion(**kwargs):
    from groq import Groq
    with Groq(api_key=GROQ_KEY, timeout=60, max_retries=1) as client:
        return client.chat.completions.create(**kwargs)


def collection_for(folder_id: int):
    from app.rag.chroma_store import get_collection
    return get_collection(folder_id)


class AssistantProviders:
    def complete(self, **kwargs):
        return completion(**kwargs)

    def collection(self, folder_id):
        return collection_for(folder_id)

    def retrieve(self, folder_id, message, ids):
        from app.rag.chroma_store import query_passages
        return query_passages(folder_id, message, RAG_TOP_K, resource_ids=ids)

    def search(self, query):
        from duckduckgo_search import DDGS
        with DDGS(timeout=15) as search:
            return [f"**{r['title']}**: {r['body']}" for r in search.text(query, max_results=5)]

    async def stream(self, messages):
        from groq import AsyncGroq
        async with AsyncGroq(api_key=GROQ_KEY, timeout=60, max_retries=1) as client:
            response = await client.chat.completions.create(
                model=MODEL, messages=messages, max_tokens=1024, stream=True)
            async for chunk in response:
                if chunk.choices and chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content
