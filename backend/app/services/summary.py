from datetime import datetime, timezone

from app.core.errors import ServiceError
from app.db.transactions import transaction
from app.models import Note
from app.repositories.folder import lock_folder
from app.services.document import prepare_document
from app.services.folder import MissingFolder
from app.services.item import ItemService


def generate_summary(db, owner, folder_id, collection_for, complete, model, mode="detailed"):
    try:
        _, report = prepare_document(db, owner, folder_id, mode, collection_for, complete, model)
    except ServiceError as exc:
        if exc.status == 404:
            raise MissingFolder("Folder not found") from exc
        return {"status": "empty" if exc.status == 422 else "error", "message": exc.detail}
    text = report.as_text()
    title = f"Summary — {mode} — {datetime.now(timezone.utc):%Y-%m-%d}"
    with transaction(db):
        if lock_folder(db, owner, folder_id) is None:
            raise MissingFolder("Folder not found")
        ItemService(db, folder_id, Note).create(title=title, content=text)
    return {"status": "success", "summary_saved": True,
            "message": f"Saved **{title}** to Notes.\n\n{text if mode in ('quick', 'comparative') else text[:500]}"}
