from hashlib import sha256
import os
from pathlib import Path
from uuid import uuid4
from typing import BinaryIO
import logging
import magic
from app.core.errors import ServiceError
from app.core.settings import MAX_UPLOAD, UPLOAD_ROOT

logger = logging.getLogger(__name__)
ALLOWED_MIME: dict[str, set[str]] = {
    ".pdf":  {"application/pdf"},
    ".txt":  {"text/plain"},
    ".md":   {"text/plain", "text/markdown"},
    ".csv":  {"text/plain", "text/csv", "application/csv"},
    ".docx": {"application/vnd.openxmlformats-officedocument.wordprocessingml.document", "application/zip"},
}
def _safe_filename(filename: str) -> str:
    name = os.path.basename(filename)
    safe = "".join(c if c.isalnum() or c in (".", "-", "_") else "_" for c in name)
    while ".." in safe:
        safe = safe.replace("..", ".")
    return safe or "upload"


def read_limited(stream: BinaryIO, limit: int) -> bytes:
    data = stream.read(limit + 1)
    if len(data) > limit:
        raise ServiceError(413, "File too large")
    if not data:
        raise ServiceError(400, "Empty file")
    return data


class ResourceStorage:
    def __init__(self, root: Path = UPLOAD_ROOT):
        self.root = root.resolve()

    def checked(self, folder_id: int, path: Path) -> Path:
        resolved = path.resolve()
        if not resolved.is_relative_to(self.root / str(folder_id)):
            raise ServiceError(400, "Invalid file location")
        return resolved

    @staticmethod
    def prepare(filename: str, stream: BinaryIO):
        if not filename or len(filename) > 255:
            raise ServiceError(400, "Invalid filename")
        name = _safe_filename(filename)
        ext = Path(name).suffix.lower()
        if ext not in ALLOWED_MIME or len(name.encode()) > 255:
            raise ServiceError(400, "Unsupported filename or file type")
        data = read_limited(stream, MAX_UPLOAD)
        try:
            detected = magic.from_buffer(data, mime=True)
        except Exception as exc:
            raise ServiceError(503, "File validation unavailable") from exc
        if detected not in ALLOWED_MIME[ext]:
            raise ServiceError(415, "File content does not match extension")
        return name, data, sha256(data).hexdigest()

    def store(self, folder_id: int, name: str, data: bytes):
        # Keep the original basename for source citations without collisions.
        path = self.checked(folder_id, self.root / str(folder_id) / uuid4().hex / name)
        path.parent.mkdir(parents=True, exist_ok=False)
        try:
            with path.open("xb") as output:
                output.write(data)
        except Exception:
            self.discard(path)
            raise
        return path

    @staticmethod
    def discard(path: Path):
        try:
            path.unlink(missing_ok=True)
            path.parent.rmdir()
        except OSError:
            logger.error("upload_cleanup_failed")


def save_picture(stream: BinaryIO, destination: Path):
    from io import BytesIO
    from PIL import Image
    from app.core.settings import MAX_AVATAR

    data = read_limited(stream, MAX_AVATAR)
    try:
        with Image.open(BytesIO(data), formats=["JPEG", "PNG", "GIF", "WEBP"]) as image:
            if image.width * image.height > 16_000_000:
                raise ServiceError(413, "Image resolution too large")
            normalized = image.convert("RGBA")
    except (ValueError, OSError, Image.DecompressionBombError) as exc:
        raise ServiceError(400, "Invalid image format") from exc
    destination.parent.mkdir(parents=True, exist_ok=True)
    tmp = destination.with_name(f"{uuid4().hex}.tmp")
    try:
        normalized.save(tmp, format="PNG")
        tmp.replace(destination)
    finally:
        tmp.unlink(missing_ok=True)


def file_digest(path: Path):
    digest = sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(65536), b""):
            digest.update(block)
    return digest.hexdigest()
