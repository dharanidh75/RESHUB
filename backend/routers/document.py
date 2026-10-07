import os
import io
import re
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from database import get_db, Folder, Note, Resource
from auth import get_current_user, User

router = APIRouter(tags=["document"])


def _build_summary_text(folder: Folder, notes: list, rag_summary: str) -> str:
    lines = [
        f"PROJECT: {folder.name}",
        f"Generated: {datetime.utcnow().strftime('%Y-%m-%d %H:%M')} UTC",
        "",
        "=" * 60,
        "PROJECT SUMMARY",
        "=" * 60,
        rag_summary,
        "",
    ]
    if notes:
        lines += ["=" * 60, "NOTES", "=" * 60]
        for n in notes:
            lines += [f"\n[ {n.title} ]", n.content or "", ""]
    return "\n".join(lines)


def _make_docx(folder: Folder, notes: list, rag_summary: str) -> io.BytesIO:
    from docx import Document
    from docx.shared import Pt, RGBColor
    from docx.enum.text import WD_ALIGN_PARAGRAPH

    doc = Document()

    title = doc.add_heading(folder.name, level=0)
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER

    sub = doc.add_paragraph(f"Generated on {datetime.utcnow().strftime('%B %d, %Y')}")
    sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    sub.runs[0].font.color.rgb = RGBColor(0x6B, 0x8F, 0xA3)

    doc.add_heading("Project Summary", level=1)
    doc.add_paragraph(rag_summary)

    if notes:
        doc.add_heading("Notes", level=1)
        for n in notes:
            doc.add_heading(n.title or "Untitled", level=2)
            doc.add_paragraph(n.content or "")

    buf = io.BytesIO()
    doc.save(buf)
    buf.seek(0)
    return buf


def _make_pdf(folder: Folder, notes: list, rag_summary: str) -> io.BytesIO:
    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.lib.units import cm
        from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
        from reportlab.lib.colors import HexColor

        buf = io.BytesIO()
        doc = SimpleDocTemplate(buf, pagesize=A4,
                                leftMargin=2*cm, rightMargin=2*cm,
                                topMargin=2*cm, bottomMargin=2*cm)
        styles = getSampleStyleSheet()
        accent = HexColor("#2b6777")

        title_style = ParagraphStyle("title", parent=styles["Title"],
                                     textColor=accent, fontSize=22, spaceAfter=6)
        h1_style = ParagraphStyle("h1", parent=styles["Heading1"],
                                  textColor=accent, fontSize=14, spaceAfter=4)
        h2_style = ParagraphStyle("h2", parent=styles["Heading2"],
                                  textColor=HexColor("#1a4f5c"), fontSize=12, spaceAfter=4)
        body_style = ParagraphStyle("body", parent=styles["Normal"],
                                    fontSize=10, leading=16, spaceAfter=8)

        story = [
            Paragraph(folder.name, title_style),
            Paragraph(f"Generated {datetime.utcnow().strftime('%B %d, %Y')}", styles["Normal"]),
            Spacer(1, 0.5*cm),
            Paragraph("Project Summary", h1_style),
            Spacer(1, 0.2*cm),
        ]

        for para in rag_summary.split("\n\n"):
            story.append(Paragraph(para.replace("\n", "<br/>"), body_style))

        if notes:
            story += [Spacer(1, 0.5*cm), Paragraph("Notes", h1_style)]
            for n in notes:
                story.append(Paragraph(n.title or "Untitled", h2_style))
                story.append(Paragraph((n.content or "").replace("\n", "<br/>"), body_style))
                story.append(Spacer(1, 0.3*cm))

        doc.build(story)
        buf.seek(0)
        return buf

    except ImportError:
        raise HTTPException(500, "reportlab not installed.")


def _make_ppt(folder: Folder, rag_summary: str) -> io.BytesIO:
    try:
        from pptx import Presentation
        prs = Presentation()
        
        # Title slide
        title_slide_layout = prs.slide_layouts[0]
        slide = prs.slides.add_slide(title_slide_layout)
        slide.shapes.title.text = folder.name
        slide.placeholders[1].text = f"Project Overview\nGenerated on {datetime.utcnow().strftime('%Y-%m-%d')}"

        # Parse slides from markdown-like output (assuming the LLM separates slides with "---" or "SLIDE:")
        slide_blocks = re.split(r'\n---\n|\n(?=SLIDE \d+:)', rag_summary)
        
        for block in slide_blocks:
            block = block.strip()
            if not block:
                continue
            
            lines = block.split('\n')
            slide_title = lines[0].replace("SLIDE", "").replace(":", "").strip()
            body_text = "\n".join(lines[1:]).strip()

            bullet_slide_layout = prs.slide_layouts[1]
            slide = prs.slides.add_slide(bullet_slide_layout)
            
            if slide.shapes.title:
                slide.shapes.title.text = slide_title
            
            if len(slide.placeholders) > 1:
                tf = slide.placeholders[1].text_frame
                tf.text = body_text

        buf = io.BytesIO()
        prs.save(buf)
        buf.seek(0)
        return buf
    except ImportError:
        raise HTTPException(500, "python-pptx not installed.")


def _make_spreadsheet(folder: Folder, rag_summary: str) -> io.BytesIO:
    try:
        import openpyxl
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Project Data"
        
        # The prompt asks for tabular CSV format separated by pipes |
        for r_idx, line in enumerate(rag_summary.split("\n"), 1):
            if not line.strip() or line.startswith("```"):
                continue
            cols = [c.strip() for c in line.split("|") if c.strip()]
            for c_idx, val in enumerate(cols, 1):
                ws.cell(row=r_idx, column=c_idx, value=val)
                
        buf = io.BytesIO()
        wb.save(buf)
        buf.seek(0)
        return buf
    except ImportError:
        raise HTTPException(500, "openpyxl not installed.")


@router.post("/folders/{folder_id}/generate-document/")
def generate_document(
    folder_id: int,
    fmt: str = Query("docx", regex="^(docx|pdf|ppt|spreadsheet)$"),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    folder = db.query(Folder).filter(Folder.id == folder_id, Folder.user_id == user.id, Folder.deleted_at.is_(None)).first()
    if not folder:
        raise HTTPException(404, "Folder not found")

    notes = db.query(Note).filter(Note.folder_id == folder_id, Note.deleted_at.is_(None)).all()
    filtered_notes = [n for n in notes if not (n.title and n.title.startswith("Summary —"))]

    # Retrieve ALL chunks from ChromaDB
    from rag.chroma_store import get_collection
    try:
        collection = get_collection(folder_id)
        chroma_data = collection.get()
        all_chunks = chroma_data.get("documents", []) if chroma_data else []
        print(f"[Document Gen] Retrieved {len(all_chunks)} chunks for folder {folder_id}")
    except Exception as e:
        print(f"[Document Gen] ChromaDB retrieval failed: {e}")
        all_chunks = []

    context = "\n\n".join(all_chunks[:25]) if all_chunks else "[No indexed resource content available]"

    notes_text = "\n".join([f"- {n.title}: {(n.content or '')[:300]}" for n in filtered_notes])

    # Distinct Prompts based on format
    if fmt in ["docx", "pdf"]:
        prompt = (
            f"You are a Senior Project Analyst for ResHub, tasked with generating a comprehensive, highly professional executive summary.\n"
            f"Project Name: '{folder.name}'\n"
            f"RESOURCE CONTENT:\n{context}\n\n"
            f"PROJECT NOTES:\n{notes_text or '(None)'}\n\n"
            "TASK: Synthesize the provided resources and notes into a cohesive, structured, and formal project document.\n"
            "INSTRUCTIONS:\n"
            "1. Start with an 'Executive Summary' outlining the core purpose and high-level goals.\n"
            "2. Break down 'Key Findings & Technical Details' extensively.\n"
            "3. Include an 'Actionable Insights & Next Steps' section. WARNING: You must ONLY list next steps explicitly stated in the resources. Do NOT invent standard industry next steps. If there are no next steps in the resources, write EXACTLY and ONLY: 'No specific next steps were identified in the source material.'\n"
            "4. Maintain a highly professional, corporate tone throughout.\n"
            "5. Format the output in well-structured paragraphs with clear line breaks (do not use markdown headers, just plain text paragraphs).\n"
            "6. Ensure the document is sufficiently detailed and polished."
        )
    elif fmt == "ppt":
        prompt = (
            f"You are an Expert Corporate Presentation Designer for ResHub.\n"
            f"Project Name: '{folder.name}'\n"
            f"RESOURCE CONTENT:\n{context}\n\n"
            "TASK: Create a professional 5-slide presentation outline that effectively communicates the core themes of the resources.\n"
            "STRICT FORMATTING RULES:\n"
            "1. Separate each slide exactly with the string `---` on a new line.\n"
            "2. The first line of EVERY slide block MUST be the title prefixed with `SLIDE: ` (e.g., `SLIDE: Introduction to Project`).\n"
            "3. Follow the title with exactly 3 to 5 highly concise, impactful bullet points.\n"
            "4. Do NOT include any introductory or concluding text, or markdown formatting outside this structure.\n"
            "5. Slide 1 should be a Title/Agenda, Slides 2-4 should be Core Insights, and Slide 5 should be Conclusion/Next Steps."
        )
    elif fmt == "spreadsheet":
        prompt = (
            f"You are a Senior Data Analyst for ResHub. Your task is to extract structured tabular data from unstructured text.\n"
            f"Project Name: '{folder.name}'\n"
            f"RESOURCE CONTENT:\n{context}\n\n"
            "TASK: Extract all key entities, metrics, timelines, or action items into a clean, comprehensive data table.\n"
            "STRICT FORMATTING RULES:\n"
            "1. Return ONLY the raw tabular data. Absolutely no conversational text or markdown table syntax (e.g. no `|---|---`).\n"
            "2. Separate each column with a single pipe character `|`.\n"
            "3. The first row must be the header row (e.g. `Category | Description | Value/Status | Notes`).\n"
            "4. Ensure columns are logical and rows are comprehensively populated based on the resources provided."
        )

    from langchain_groq import ChatGroq
    from langchain_core.messages import SystemMessage, HumanMessage

    llm = ChatGroq(
        groq_api_key=os.getenv("GROQ_API_KEY"),
        model_name="openai/gpt-oss-20b",
        temperature=0.2,
    )

    response = llm.invoke([
        SystemMessage(content="You are a ResHub professional AI. Synthesize strictly from provided resources. Do not generate fabricated content."),
        HumanMessage(content=prompt),
    ])
    rag_summary = response.content

    safe_name = "".join(c if c.isalnum() or c in ("-", "_") else "_" for c in folder.name)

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