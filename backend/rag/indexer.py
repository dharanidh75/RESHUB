import os
# pyrefly: ignore [missing-import]
from rag.chroma_store import add_documents


def _chunk_text(text: str, chunk_size: int = 500, overlap: int = 50) -> list[str]:
    """Split text into overlapping chunks."""
    chunks = []
    start = 0
    while start < len(text):
        end = min(start + chunk_size, len(text))
        if end < len(text):
            split = max(text.rfind(mark, start + chunk_size // 2, end)
                        for mark in ("\n", ". ", " "))
            if split > start + overlap:
                end = split + 1
        chunks.append(text[start:end].strip())
        if end == len(text):
            break
        start = end - overlap
    return chunks


def _extract_text(filepath: str) -> str:
    """Extract raw text from supported file types."""
    ext = os.path.splitext(filepath)[1].lower()

    if ext == ".docx":
        from docx import Document
        doc = Document(filepath)
        return "\n".join(p.text for p in doc.paragraphs)

    elif ext in (".txt", ".md", ".csv"):
        with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
            return f.read()

    else:
        raise ValueError(f"Unsupported file type: {ext}")


def index_file(filepath: str, folder_id: int, resource_id: int):
    """Extract, chunk, and embed a file into the folder's ChromaDB collection."""
    filename = os.path.basename(filepath)
    if filename.lower().endswith(".pdf"):
        from pypdf import PdfReader
        pages = ((i, page.extract_text() or "") for i, page in enumerate(PdfReader(filepath).pages, 1))
    else:
        pages = [(None, _extract_text(filepath))]

    docs, metadatas = [], []
    for page, text in pages:
        for chunk in _chunk_text(text):
            if not chunk:
                continue
            meta = {"source": filename, "folder_id": folder_id,
                    "resource_id": resource_id, "chunk": len(docs)}
            if page is not None:
                meta["page"] = page
            metadatas.append(meta)
            docs.append(chunk)
    if not docs:
        raise ValueError("No extractable text")
    ids = [f"r{resource_id}_c{i}" for i in range(len(docs))]

    add_documents(folder_id, docs, metadatas, ids)
    return True
