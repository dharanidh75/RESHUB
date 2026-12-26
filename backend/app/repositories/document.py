from sqlalchemy import func, select
from app.models import Note, Folder, Resource
from app.repositories.folder import active_folder


def inputs(db, owner, folder_id, limit, *, files_only=False):
    def scoped(model, *columns):
        return select(*columns).join(Folder).where(
            *active_folder(folder_id, owner), model.deleted_at.is_(None)
        ).order_by(model.id.desc()).limit(limit + 1)

    notes = scoped(Note, Note.id, Note.title, func.substr(Note.content, 1, 1201)).where(
        ~Note.title.startswith("Summary —"))
    files = scoped(Resource, Resource.id, Resource.filename, Resource.indexed)
    return ([] if files_only else db.execute(notes).all()), db.execute(files).all()
