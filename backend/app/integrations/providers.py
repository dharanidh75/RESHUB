"""Provider adapters. Import and open clients only for operations that need them."""

import logging

from app.core.settings import GROQ_KEY, MODEL, RAG_TOP_K



def log_rejection(exc, stage):
    # Never log raw provider bodies, which can contain user documents.
    body = getattr(exc, "body", None)
    error = body.get("error", body) if isinstance(body, dict) else {}
    code = error.get("code") if isinstance(error, dict) else None
    if code not in ("json_validate_failed", "tool_use_failed", "context_length_exceeded",
                    "invalid_request_error", "model_decommissioned"):
        code = "unknown"
    logging.warning("provider_rejected stage=%s status=400 code=%s", stage, code)
    return code


def completion(**kwargs):
    from groq import BadRequestError, Groq
    with Groq(api_key=GROQ_KEY, timeout=60, max_retries=1) as client:
        try:
            return client.chat.completions.create(**kwargs)
        except BadRequestError as exc:
            code = log_rejection(exc, "routing" if "tools" in kwargs else "completion")
            # Retry JSON generation once without provider-side formatting.
            # The caller still validates the schema and source quotations.
            if (kwargs.get("response_format") != {"type": "json_object"} or
                    (code != "json_validate_failed" and "response_format" not in str(exc))):
                raise
            kwargs.pop("response_format")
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
        from groq import AsyncGroq, BadRequestError
        async with AsyncGroq(api_key=GROQ_KEY, timeout=60, max_retries=1) as client:
            try:
                response = await client.chat.completions.create(
                    model=MODEL, messages=messages, max_tokens=1024, stream=True)
            except BadRequestError as exc:
                log_rejection(exc, "stream")
                raise
            async for chunk in response:
                if chunk.choices and chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content
