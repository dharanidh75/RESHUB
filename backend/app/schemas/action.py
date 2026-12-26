"""Validated create-only batches. No caller-supplied owner or project IDs."""
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator


class Creation(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)
    kind: Literal["create_folder", "create_note", "create_todo"]
    name: str = Field(min_length=1, max_length=500)

    @model_validator(mode="after")
    def valid_name(self):
        limit = {"create_folder": 200, "create_note": 300, "create_todo": 500}[self.kind]
        if len(self.name) > limit or any(ord(c) < 32 for c in self.name):
            raise ValueError("Invalid name")
        return self


class CreateBatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    actions: list[Creation] = Field(min_length=2, max_length=21)

    @model_validator(mode="after")
    def unambiguous(self):
        if any(a.kind == "create_folder" for a in self.actions[1:]):
            raise ValueError("A single new folder must come first")
        if len({(a.kind, a.name.casefold()) for a in self.actions}) != len(self.actions):
            raise ValueError("Duplicate action")
        return self
