import io
import re
from datetime import datetime
from xml.sax.saxutils import escape
from app.schemas.folder import FolderView
from app.core.errors import ServiceError


def _make_docx(folder: FolderView, notes: list, rag_summary: str) -> io.BytesIO:
    from docx import Document
    from docx.shared import RGBColor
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


def _make_pdf(folder: FolderView, notes: list, rag_summary: str) -> io.BytesIO:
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
            Paragraph(escape(folder.name), title_style),
            Paragraph(f"Generated {datetime.utcnow().strftime('%B %d, %Y')}", styles["Normal"]),
            Spacer(1, 0.5*cm),
            Paragraph("Project Summary", h1_style),
            Spacer(1, 0.2*cm),
        ]

        for para in rag_summary.split("\n\n"):
            story.append(Paragraph(escape(para).replace("\n", "<br/>"), body_style))

        if notes:
            story += [Spacer(1, 0.5*cm), Paragraph("Notes", h1_style)]
            for n in notes:
                story.append(Paragraph(escape(n.title or "Untitled"), h2_style))
                story.append(Paragraph(escape(n.content or "").replace("\n", "<br/>"), body_style))
                story.append(Spacer(1, 0.3*cm))

        doc.build(story)
        buf.seek(0)
        return buf

    except ImportError:
        raise ServiceError(503, "reportlab not installed.")


def _make_ppt(folder: FolderView, rag_summary: str) -> io.BytesIO:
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
        raise ServiceError(503, "python-pptx not installed.")


def _make_spreadsheet(folder: FolderView, rag_summary: str) -> io.BytesIO:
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
                ws.cell(row=r_idx, column=c_idx, value=val).data_type = "s"
                
        buf = io.BytesIO()
        wb.save(buf)
        buf.seek(0)
        return buf
    except ImportError:
        raise ServiceError(503, "openpyxl not installed.")


