import json
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock

from app.agents.document_prompts import BRIEFS
from app.core.errors import ServiceError
from app.services.document import ReportBuilder


def reply(source=1, quote="Evidence", text="Summary text"):
    content = json.dumps({"sections": [{"heading": "Results", "findings": [
        {"source": source, "text": text, "quote": quote}]}]})
    return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=content))])


class Reports(TestCase):
    def test_modes_and_invalid_evidence(self):
        client = Mock(return_value=reply())
        builder = ReportBuilder(client, "fake")
        for mode in BRIEFS:
            report = builder.build({1: "Evidence"}, {1: "Input"}, True, mode)
            self.assertIn("Partial coverage", report.as_text())
            self.assertIn(BRIEFS[mode], client.call_args.kwargs["messages"][0]["content"])
        for invalid in [reply(2), reply(quote="Fabricated"), reply(text="x"*181)]:
            client.return_value = invalid
            with self.assertRaises(ServiceError):
                builder.build({1: "Evidence"}, {1: "Input"}, False, "quick")

    def test_hierarchical(self):
        client = Mock(side_effect=[reply(), reply(11), reply(11)])
        report = ReportBuilder(client, "fake").build(
            dict.fromkeys(range(1, 12), "Evidence"), {11: "Last"}, False, "technical")
        self.assertEqual(client.call_count, 3)
        self.assertEqual(report.references, {11: "Last"})

    def test_merged_quotes_cannot_fabricate_an_excerpt(self):
        first = reply(quote="Alpha")
        data = json.loads(first.choices[0].message.content)
        data["sections"][0]["findings"].append({"source": 1, "text": "Other", "quote": "Beta"})
        first.choices[0].message.content = json.dumps(data)
        client = Mock(side_effect=[first, reply(11), reply(quote="Alpha Beta")])
        with self.assertRaises(ServiceError):
            ReportBuilder(client, "fake").build(
                {1: "Alpha and Beta", **dict.fromkeys(range(2, 12), "Evidence")},
                {1: "First", 11: "Last"}, False, "detailed")

    def test_large_report_layout(self):
        from pypdf import PdfReader
        from pptx import Presentation
        from app.schemas.document import Finding, Section, Report
        from app.views.document_renderers import _make_pdf, _make_ppt
        folder = SimpleNamespace(name="Large report")
        sections = [Section(heading=f"Topic {i}", findings=[
            Finding(source=i, text="W"*180, quote="W"*180) for _ in range(4)
        ]) for i in range(1, 7)]
        report = Report(mode="detailed", sections=sections, partial=False,
                        references={i: f"Source {i}" for i in range(1, 7)})
        slides = Presentation(_make_ppt(folder, report)).slides
        self.assertEqual(len(slides), 17)
        self.assertTrue(any(shape.has_chart for shape in slides[14].shapes))
        pdf = PdfReader(_make_pdf(folder, [], report))
        self.assertIn("Topic 6", pdf.pages[0].extract_text())
        self.assertIn("References", pdf.pages[-1].extract_text())

    def test_export_content_contracts(self):
        from app.services.export import export_report
        from app.agents.document_prompts import EXPORT_FORMATS
        sources = {i: f"Experiment {i} measures the effect of attention on translation." for i in range(1, 9)}
        labels = {i: f"Study {i}" for i in sources}
        for fmt, brief in EXPORT_FORMATS.items():
            payload = {"sections": [{"heading": f"Topic {k}", "findings": [
                {"source": i, "text": f"Observation {i}"} for i in range(k, k+4)
            ]} for k in (1, 5)]}
            client = Mock(return_value=SimpleNamespace(choices=[
                SimpleNamespace(message=SimpleNamespace(content=json.dumps(payload)))]))
            report = export_report(sources, labels, False, "technical", fmt, client, "fake")
            system = client.call_args.kwargs["messages"][0]["content"]
            self.assertIn(brief, system)
            self.assertIn(BRIEFS["technical"], system)
            self.assertEqual(len(report.references), 8)
            self.assertEqual(report.sections[0].findings[0].quote, sources[1])

    def test_export_fallback_depth_and_noise(self):
        from app.services.export import export_report
        from app.views.document_renderers import _make_pdf, _make_docx, _make_ppt, _make_spreadsheet
        from pypdf import PdfReader
        from docx import Document
        from pptx import Presentation
        from openpyxl import load_workbook
        sources = {i: " ".join(f"Layer {i} uses attention to process sequence number {j}."
                               for j in range(10)) for i in range(1, 4)}
        sources[4] = "Exam Preparation Notes"
        sources[5] = "CISCOU -3005https://en.wikipedia.org/wiki/Graph_theoryFor Building!"
        sources[6] = "Ashish, with Illia, designed and implemented the first Transformer models."
        labels = {i: f"Study {i}" for i in sources}
        client = Mock(return_value=SimpleNamespace(choices=[SimpleNamespace(
            message=SimpleNamespace(content="invalid"))]))
        folder = SimpleNamespace(name="DL")
        def make(fmt, mode="exam-note"):
            return export_report(sources, labels, False, mode, fmt, client, "fake")
        doc = Document(_make_docx(folder, make("docx")))
        self.assertEqual(sum("Layer " in p.text for p in doc.paragraphs), 24)
        self.assertTrue(any("Self-check" in p.text for p in doc.paragraphs))
        pdf = PdfReader(_make_pdf(folder, [], make("pdf")))
        text = " ".join(page.extract_text() for page in pdf.pages)
        self.assertEqual(text.count("Layer "), 18)
        self.assertNotIn("wikipedia", text)
        self.assertNotIn("Ashish", text)
        slides = Presentation(_make_ppt(folder, make("ppt"))).slides
        self.assertEqual(sum("Layer " in s.notes_slide.notes_text_frame.text for s in slides), 6)
        sheet = load_workbook(_make_spreadsheet(folder, make("spreadsheet"))).active
        self.assertEqual(sheet.max_row, 25)
        self.assertEqual(len(make("docx", "quick").sections[0].findings), 3)
