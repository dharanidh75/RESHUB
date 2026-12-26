import re
from typing import Annotated, Literal
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator
from folder_schemas import FolderName


class Schema(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Proposal(Schema):
    request_id: UUID
    goal: str = Field(min_length=1, max_length=3000)
    folder_id: int | None = Field(None, gt=0, strict=True)


class FolderStep(Schema):
    tool: Literal["folder"]
    name: FolderName


class NoteStep(Schema):
    tool: Literal["note"]
    title: str = Field(min_length=1, max_length=300)
    content: str = Field(min_length=1, max_length=4000)


class TaskStep(Schema):
    tool: Literal["tasks"]
    items: list[Annotated[str, StringConstraints(min_length=1, max_length=500)]] = Field(min_length=1, max_length=20)


class PdfStep(Schema):
    tool: Literal["pdf"]


Step = Annotated[FolderStep | NoteStep | TaskStep | PdfStep, Field(discriminator="tool")]


class Plan(Schema):
    steps: list[Step] = Field(min_length=1, max_length=32)

    def check_counts(self, goal):
        groups = [step.items for step in self.steps if step.tool == "tasks"]
        count = re.search(r"\b(\d{1,4})\s+(?:tasks?|to-?dos?)\b", goal, re.I)
        if not count:
            return
        amount = int(count[1])
        days = re.search(r"\b(\d{1,4})[ -]+days?\b", goal, re.I)
        daily = re.search(r"\b(?:per day|each day|every day|daily)\b", goal, re.I)
        if days and daily:
            if len(groups) != int(days[1]) or any(len(group) != amount for group in groups):
                raise ValueError("Daily group count mismatch")
        elif not daily and sum(map(len, groups)) != amount:
            raise ValueError("Total task count mismatch")

    @model_validator(mode="after")
    def dependencies(self):
        items = []
        for i, step in enumerate(self.steps):
            if step.tool == "folder" and i != 0:
                raise ValueError("Folder must be first")
            if step.tool == "pdf" and (i != len(self.steps)-1 or not any(
                    s.tool in {"note", "tasks"} for s in self.steps[:i])):
                raise ValueError("PDF requires prior content and must be last")
            if step.tool == "tasks":
                items.extend(name.casefold() for name in step.items)
        if len(items) > 100 or len(set(items)) != len(items):
            raise ValueError("Invalid or repeated tasks")
        return self


class Advance(Schema):
    step: int = Field(ge=0, lt=32, strict=True)
    confirm: bool = Field(False, strict=True)
