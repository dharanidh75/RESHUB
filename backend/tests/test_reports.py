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
