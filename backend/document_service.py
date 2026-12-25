from agents.document_prompts import SYSTEM, document_prompt
from database import Note
from errors import ServiceError
from folder_service import FolderService, MissingFolder
from item_service import ItemService
from rag.evidence import excerpts
from settings import MODEL


def generate_text(prompt: str) -> str:
    from groq import Groq
    client = Groq(timeout=60, max_retries=1)
    try:
        response = client.chat.completions.create(
            model=MODEL, temperature=0.2, max_tokens=4000,
            messages=[{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}])
        return (response.choices[0].message.content or "").strip()
    finally:
        client.close()


def prepare_document(db, owner, folder_id, fmt, collection_for, generate):
    try:
        folder = FolderService(db, owner).get(folder_id)
    except MissingFolder as exc:
        raise ServiceError(404, "Folder not found") from exc
    notes = [n for n in ItemService(db, folder_id, Note).list_items()
             if not (n.title or "").startswith("Summary —")]
    chunks = excerpts(db, owner, folder_id, collection_for, 25)
    context = "\n\n".join(chunks) or "[No indexed resource content available]"
    notes_text = "\n".join(f"- {n.title}: {(n.content or '')[:300]}" for n in notes[:30])
    summary = generate(document_prompt(fmt, folder, context, notes_text))
    if not summary:
        raise ServiceError(502, "No document content generated")
    return folder, notes, summary
