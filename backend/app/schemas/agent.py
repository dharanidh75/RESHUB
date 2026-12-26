"""Contracts for model responses. No implicit conversions or extra fields."""
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field


class ModelOutput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)


class Route(ModelOutput):
    intent: Literal["search", "general", "rag", "clarify"]


class Claim(ModelOutput):
    text: str = Field(min_length=1, max_length=900)
    source: int = Field(ge=1)
    quote: str = Field(min_length=1, max_length=500)


class Answer(ModelOutput):
    claims: list[Claim] = Field(max_length=8)
