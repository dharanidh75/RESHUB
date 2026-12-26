from io import BytesIO
from textwrap import wrap
from xml.sax.saxutils import escape

from app.schemas.document import Report


def title(report):
    label = report.mode.replace("-", " ").title()
    if report.extractive:
        label += " · Source excerpts only"
    return label + (" · Partial coverage" if report.partial else "")


def saved(document):
    buf = BytesIO()
    document.save(buf)
    buf.seek(0)
    return buf


def _make_docx(folder, report):
    from docx import Document
    doc = Document()
    doc.add_heading(folder.name, 0)
    doc.add_paragraph(title(report), "Subtitle")
    for section in report.sections:
        doc.add_heading(section.heading, 1)
        for item in section.findings:
            doc.add_paragraph(f"{item.text} [{item.source}]")
            if item.quote != item.text:
                doc.add_paragraph(item.quote, "Quote")
        if report.mode == "exam-note":
            doc.add_paragraph("Self-check", "Heading 2")
            doc.add_paragraph(f"Explain {section.heading} in your own words. Which example supports your answer?")
    doc.add_heading("References", 1)
    for i, label in report.references.items():
        doc.add_paragraph(f"[{i}] {label}")
    return saved(doc)


def _make_pdf(folder, notes, report):
    """The plan service also supplies plain text for approved plan receipts."""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import SimpleDocTemplate, Paragraph, PageBreak, Spacer, Table

    buf = BytesIO()
    class Template(SimpleDocTemplate):
        def afterFlowable(self, flowable):
            if isinstance(flowable, Paragraph) and flowable.style.name == "Heading1" and self.page > 1:
                self.notify("TOCEntry", (0, escape(flowable.getPlainText()), self.page))

    doc = Template(buf, pagesize=A4, leftMargin=48, rightMargin=48)
    styles = getSampleStyleSheet()
    accent = colors.HexColor("#16616B")
    for key in ("Title", "Heading1", "Heading2"):
        styles[key].textColor = accent

    def paragraph(text, style="BodyText"):
        return Paragraph(escape(text).replace("\n", "<br/>"), styles[style])

    def footer(canvas, document):
        canvas.setFillColor(accent)
        canvas.drawRightString(545, 32, f"ResHub    /    {document.page}")

    story = [paragraph(folder.name, "Title")]
    if isinstance(report, Report):
        story.extend([paragraph(title(report), "Heading2"), Spacer(1, 45),
                      paragraph("Contents", "Heading1")])
        from reportlab.platypus.tableofcontents import TableOfContents
        from reportlab.graphics.shapes import Drawing, Rect, String
        story.append(TableOfContents())
        figure = Drawing(450, 150)
        for n, section in enumerate(report.sections):
            y = 110 - n * 20
            figure.add(String(0, y, f"Section {n+1}", fontSize=9))
            figure.add(Rect(65, y-2, 60 * len(section.findings), 11, fillColor=accent, strokeWidth=0))
            figure.add(String(75 + 60 * len(section.findings), y, str(len(section.findings))))
        story.extend([Spacer(1, 24), paragraph("Findings per section", "Heading2"), figure])
        for section in report.sections:
            story.extend([PageBreak(), paragraph(section.heading, "Heading1")])
            for item in section.findings:
                story.append(paragraph(f"{item.text} [{item.source}]"))
                if item.quote != item.text:
                    story.append(paragraph(item.quote, "Italic"))
                story.append(Spacer(1, 12))
        story.extend([PageBreak(), paragraph("References", "Heading1")])
        rows = [[f"[{i}]", paragraph(label)] for i, label in report.references.items()]
        story.append(Table(rows, colWidths=[50, 420], style=[
            ("ROWBACKGROUNDS", (0, 0), (-1, -1), [colors.aliceblue, colors.white]),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
    else:
        story.extend(paragraph(p) for p in report.split("\n\n"))
    doc.multiBuild(story, onFirstPage=footer, onLaterPages=footer)
    buf.seek(0)
    return buf


def _make_ppt(folder, report):
    from pptx import Presentation
    from pptx.util import Inches, Pt
    from pptx.dml.color import RGBColor
    from pptx.chart.data import CategoryChartData
    from pptx.enum.chart import XL_CHART_TYPE
    from pptx.enum.shapes import MSO_SHAPE
    from collections import Counter

    deck = Presentation()
    deck.slide_width = Inches(13.33)

    def box(slide, text, y, size, height, width=11.8, x=0.7, card=False):
        bounds = (Inches(x), Inches(y), Inches(width), Inches(height))
        shape = (slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, *bounds) if card
                 else slide.shapes.add_textbox(*bounds))
        if card:
            shape.fill.solid()
            shape.fill.fore_color.rgb = RGBColor.from_string("E4F3F4")
            shape.line.fill.background()
        frame = shape.text_frame
        frame.word_wrap = True
        frame.text = text
        for p in frame.paragraphs:
            p.font.name = "Calibri"
            p.font.size = Pt(size)
            p.font.color.rgb = RGBColor.from_string("125B65" if size >= 24 else "18334A")
            p.font.bold = size >= 24

    def page(heading):
        slide = deck.slides.add_slide(deck.slide_layouts[6])
        box(slide, heading, 0.35, 27, 1.2)
        box(slide, f"ResHub   /   {title(report)}   /   {len(deck.slides)}", 6.9, 12, 0.4)
        return slide

    cover = page(title(report))
    box(cover, folder.name, 1.8, 30, 4.5)
    if len(report.sections) > 1:
        overview = page("Report overview")
        for i, section in enumerate(report.sections):
            box(overview, f"{i+1}   {section.heading}", 1.6 + (i//2)*1.7,
                15, 1.5, 5.8, 0.7 + (i%2)*6, card=True)
    counts = Counter()
    for section in report.sections:
        for start in range(0, len(section.findings), 2):
            slide = page(section.heading)
            notes = []
            for j, item in enumerate(section.findings[start:start+2]):
                counts[item.source] += 1
                box(slide, f"[{item.source}]", 1.8 + j*2.4, 18, 1, 1, card=True)
                box(slide, item.text, 1.7 + j*2.4, 15 if len(item.text) > 130 else 18, 2.25, 10.3, 2)
                notes.append(f"[{item.source}] {report.references[item.source]}\n{item.quote}")
            slide.notes_slide.notes_text_frame.text = "\n\n".join(notes)
    if len(counts) > 1 and (len(set(counts.values())) > 1 or len(counts) >= 6):
        slide = page("Most cited sources · findings per source")
        chart = CategoryChartData()
        top = counts.most_common(6)
        chart.categories = [f"[{i}]" for i, _ in top]
        chart.add_series("Findings", [n for _, n in top])
        slide.shapes.add_chart(XL_CHART_TYPE.BAR_CLUSTERED, Inches(1), Inches(1.6),
                               Inches(11), Inches(5), chart)
    refs = list(report.references.items())
    for start in range(0, len(refs), 3):
        slide = page("References")
        for j, (i, label) in enumerate(refs[start:start+3]):
            box(slide, f"[{i}] {label}", 1.6+j*1.7, 15, 1.65)
    return saved(deck)


def _make_spreadsheet(folder, report):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    book = Workbook()
    sheet = book.active
    sheet.title = "Findings"
    sheet.freeze_panes = "A2"
    widths = [28, 52, 40, 52, 30]
    for col, width in zip("ABCDE", widths):
        sheet.column_dimensions[col].width = width

    def row(values):
        sheet.append(values)
        lines = 1
        for cell, width in zip(sheet[sheet.max_row], widths):
            cell.data_type = "s"
            cell.alignment = Alignment(wrap_text=True, vertical="top")
            lines = max(lines, len(wrap(cell.value, width - 5)))
            if cell.row == 1:
                cell.font = Font(bold=True, color="FFFFFF")
                cell.fill = PatternFill("solid", fgColor="125B65")
        sheet.row_dimensions[sheet.max_row].height = 18 * lines + 6

    row(["Section", "Finding", "Reference", "Evidence", "Report"])
    for section in report.sections:
        for item in section.findings:
            row([section.heading, item.text, f"[{item.source}] {report.references[item.source]}",
                 item.quote if item.quote != item.text else "Verbatim excerpt", title(report)])
    sheet.auto_filter.ref = sheet.dimensions
    return saved(book)
