from app.agents.document_prompts import SYSTEM, document_prompt
from app.models import Note
from app.core.errors import ServiceError
from app.services.folder import FolderService, MissingFolder
from app.services.item import ItemService
from app.rag.evidence import excerpts
from app.core.settings import MODEL
from app.integrations.providers import collection_for as project_collection, completion


def generate_text(prompt: str) -> str:
    response = completion(
        model=MODEL, temperature=0.2, max_tokens=4000,
        messages=[{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}])
    return (response.choices[0].message.content or "").strip()


def prepare_document(db, owner, folder_id, fmt, collection_for=project_collection, generate=generate_text):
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
