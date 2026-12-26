"""Only the application can attach a citation to a generated sentence."""
from dataclasses import dataclass
import json
import logging
import re

from pydantic import ValidationError
from app.agents.prompts import GROUNDED_ANSWER, PROMPT_VERSION
from app.schemas.agent import Answer
from app.schemas.model_json import unwrap_json
from app.core.settings import MODEL, RAG_CONTEXT_BYTES

NO_EVIDENCE = "I couldn’t find supporting evidence in this project. Check the indexed files or rephrase the question."


@dataclass(frozen=True)
class Passage:
    key: str
    label: str
    text: str


def normalized(value):
    return " ".join(value.split())


def render(payload, passages):
    answer = Answer.model_validate_json(unwrap_json(payload))
    lines, cited = [], {}
    for claim in answer.claims:
        if claim.source > len(passages) or re.search(r"\[|\]|https?://", claim.text):
            raise ValueError("Invalid citation")
        passage = passages[claim.source - 1]
        quote, source = normalized(claim.quote), normalized(passage.text)
        if len(quote) < min(8, len(source)) or quote not in source:
            raise ValueError("Unverified quote")
        lines.append(f"{claim.text} {passage.label}")
        cited[passage.key] = passage
    return "\n\n".join(lines) or NO_EVIDENCE, list(cited.values())


def answer_question(complete, history, memory, passages):
    selected, budget = [], RAG_CONTEXT_BYTES
    for passage in passages:
        text = passage.text.encode()[:budget].decode(errors="ignore").strip()
        if not text:
            break
        selected.append(Passage(passage.key, passage.label, text))
        budget -= len(text.encode())
    if not selected:
        return NO_EVIDENCE, []
    data = {"memory": memory, "conversation": history, "excerpts": [
        {"source": i, "text": p.text} for i, p in enumerate(selected, 1)]}
    response = complete(model=MODEL, temperature=0, max_tokens=1200,
                        response_format={"type": "json_object"}, messages=[
                            {"role": "system", "content": GROUNDED_ANSWER},
                            {"role": "user", "content": json.dumps(data, ensure_ascii=False)}])
    try:
        return render(response.choices[0].message.content or "", selected)
    except (ValidationError, ValueError, IndexError, TypeError):
        logging.warning("unverified_rag_response prompt=%s", PROMPT_VERSION)
        return "I couldn’t verify the citations for this answer. Please retry.", []
