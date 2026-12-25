from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from database import get_db, User
from auth import get_current_user
from document_renderers import _make_docx, _make_pdf, _make_ppt, _make_spreadsheet
from document_service import generate_text, prepare_document

router = APIRouter(tags=["document"])


@router.post("/folders/{folder_id}/generate-document/")
def generate_document(
    folder_id: int,
    fmt: str = Query("docx", regex="^(docx|pdf|ppt|spreadsheet)$"),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    from rag.chroma_store import get_collection
    folder, filtered_notes, rag_summary = prepare_document(
        db, user.id, folder_id, fmt, get_collection, generate_text)
    safe_name = "".join(c if (c.isascii() and c.isalnum()) or c in ("-", "_") else "_" for c in folder.name)

    if fmt == "pdf":
        buf = _make_pdf(folder, filtered_notes, rag_summary)
        return StreamingResponse(
            buf,
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="{safe_name}_document.pdf"'},
        )
    elif fmt == "ppt":
        buf = _make_ppt(folder, rag_summary)
        return StreamingResponse(
            buf,
            media_type="application/vnd.openxmlformats-officedocument.presentationml.presentation",
            headers={"Content-Disposition": f'attachment; filename="{safe_name}_presentation.pptx"'},
        )
    elif fmt == "spreadsheet":
        buf = _make_spreadsheet(folder, rag_summary)
        return StreamingResponse(
            buf,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f'attachment; filename="{safe_name}_data.xlsx"'},
        )
    else:
        buf = _make_docx(folder, filtered_notes, rag_summary)
        return StreamingResponse(
            buf,
            media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            headers={"Content-Disposition": f'attachment; filename="{safe_name}_document.docx"'},
        )