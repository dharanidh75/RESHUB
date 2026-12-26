"""Idempotent external cleanup. Only operate on identifiers from locked owner records."""
from pathlib import Path
import shutil
from firebase_admin import auth
from app.core.settings import PROFILE_ROOT, UPLOAD_ROOT, USERS_PATH


def delete_identity(uid: str):
    try:
        auth.delete_user(uid)
    except auth.UserNotFoundError:
        return  # Previous attempt already completed this step.


def delete_collection(client, name: str):
    from chromadb.errors import NotFoundError
    try:
        client.delete_collection(name=name)
    except NotFoundError:
        return


def remove_directory(root: Path, key: str):
    if not key or key in (".", "..") or "/" in key or "\\" in key or Path(key).name != key:
        raise ValueError("Invalid storage identifier")
    parent = root.resolve()
    target = parent / key
    if target.is_symlink() or target.resolve().parent != parent:
        raise ValueError("Unsafe storage path")
    if target.exists():
        shutil.rmtree(target)


def purge_vectors(memory_id: str | None, folder_ids: list[int]):
    from app.rag.chroma_store import _get_client, _collection_name
    from app.integrations.legacy_memory import get_chroma_memory_client
    for folder_id in folder_ids:
        delete_collection(_get_client(), _collection_name(folder_id))
    if memory_id:
        delete_collection(get_chroma_memory_client(), f"user_mem_{memory_id}")


def purge_data(user_id: int, memory_id: str | None, folder_ids: list[int]):
    purge_vectors(memory_id, folder_ids)
    for folder_id in folder_ids:
        remove_directory(UPLOAD_ROOT, str(folder_id))
    if memory_id:
        remove_directory(USERS_PATH, memory_id)
    (PROFILE_ROOT / f"{user_id}.png").unlink(missing_ok=True)
