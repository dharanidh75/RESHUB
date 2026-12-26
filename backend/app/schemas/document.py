from typing import Annotated, Literal
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

Mode = Literal["quick", "detailed", "technical", "literature-review", "comparative",
               "research-gap", "progress-report", "exam-note"]
Line = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1,
                                       max_length=180, pattern=r"^[^\x00-\x1f]+$")]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Finding(StrictModel):
    text: Line
    source: int = Field(ge=1)
    quote: Line


class Section(StrictModel):
    heading: Line = Field(max_length=65)
    findings: list[Finding] = Field(min_length=1, max_length=4)


class Outline(StrictModel):
    sections: list[Section] = Field(min_length=1, max_length=6)


class Report(BaseModel):
    mode: Mode
    sections: list[Section]
    references: dict[int, str]
    partial: bool
    extractive: bool = False

    def as_text(self):
        lines = [self.mode.replace("-", " ").title()]
        if self.partial:
            lines.append("Partial coverage. Some project content was omitted.")
        for section in self.sections:
            lines.extend(["", section.heading])
            lines.extend(f"- {f.text} [{f.source}]" for f in section.findings)
        lines.extend(["", "References"])
        lines.extend(f"[{i}] {label}" for i, label in self.references.items())
        return "\n".join(lines)


class ExportPoint(StrictModel):
    text: Line
    source: int = Field(ge=1)


class ExportSection(StrictModel):
    heading: Line = Field(max_length=65)
    findings: list[ExportPoint] = Field(min_length=1, max_length=4)


class ExportOutline(StrictModel):
    sections: list[ExportSection] = Field(min_length=1, max_length=6)
