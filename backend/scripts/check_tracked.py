"""Read NUL-separated Git paths without reading or logging sensitive contents."""
from pathlib import PurePosixPath
import sys


def forbidden(path):
    name = PurePosixPath(path).name
    return (path.startswith(("backend/data/", "backend/users/", "backend/uploads/",
                             "backend/chroma_data/", "backend/chroma_memory_db/"))
            or name in {"serviceAccountKey.json", "newrelic.ini", ".env"}
            or name.startswith(".env.") and name != ".env.example"
            or "__pycache__" in PurePosixPath(path).parts
            or ".reshub.bak." in name
            or name.endswith((".pyc", ".pyo", ".sqlite3", ".pem")))


if __name__ == "__main__":
    paths = sys.stdin.buffer.read().decode(errors="replace").split("\0")
    count = sum(forbidden(path) for path in paths)
    if count:
        sys.exit(f"Remove {count} tracked runtime or credential files from the Git index.")
