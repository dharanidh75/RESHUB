"""Generate a bounded project summary and save it through the note service."""
import json
from datetime import datetime, timezone

from app.agents.prompts import SUMMARY_SYSTEM
from app.models import Note
from app.repositories.folder import resource_headers, lock_folder
from app.services.folder import FolderService, MissingFolder
from app.services.item import ItemService
from app.db.transactions import transaction
from app.rag.evidence import excerpts as active_excerpts


def generate_summary(db, owner: int, folder_id: int, collection_for, complete, model: str) -> dict:
    folder = FolderService(db, owner).get(folder_id)
    resources = resource_headers(db, folder_id, owner)
    notes = ItemService(db, folder_id, Note)
    rows = notes.list_items()
    excerpts = []
    if any(r.indexed for r in resources):
        excerpts = active_excerpts(db, owner, folder_id, collection_for, 16)
    if not rows and not excerpts:
        return {"status": "empty", "message": "Add notes or wait for searchable resources first."}

    evidence = json.dumps({
        "project": folder.name,
        "files": [r.filename for r in resources[:50]],
        "indexed": sum(bool(r.indexed) for r in resources),
        "total": len(resources),
        "excerpts": excerpts[:15],
        "partial": len(excerpts) > 15 or len(rows) > 30 or len(resources) > 50,
        "notes": [[n.title, (n.content or "")[:200]] for n in rows[:30]],
    })
    response = complete(
        model=model, max_tokens=1200,
        messages=[{"role": "system", "content": SUMMARY_SYSTEM},
                  {"role": "user", "content": evidence}],
    )
    text = (response.choices[0].message.content or "").strip()
    if not text:
        return {"status": "empty", "message": "No summary generated. Please retry."}
    title = f"Summary — {datetime.now(timezone.utc):%Y-%m-%d}"
    with transaction(db):
        if lock_folder(db, owner, folder_id) is None:
            raise MissingFolder("Folder not found")
        notes.create(title=title, content=text)
    return {"status": "success", "summary_saved": True,
            "message": f"Saved **{title}** to Notes.\n\n{text[:500]}"}
