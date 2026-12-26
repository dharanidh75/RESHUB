from datetime import datetime, timezone
from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from pydantic import BaseModel, ConfigDict, Field, NaiveDatetime, field_validator, model_validator


class Timing(BaseModel):
    model_config = ConfigDict(extra="forbid")
    start: NaiveDatetime
    zone: str = Field(min_length=1, max_length=64)
    minutes: int = Field(ge=5, le=720, strict=True)
    reminder: int | None = Field(default=None, ge=0, le=10080, strict=True)

    @field_validator("zone")
    @classmethod
    def known_zone(cls, value):
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise ValueError("Unknown time zone") from exc
        return value

    @field_validator("start")
    @classmethod
    def valid_time(cls, value):
        if not 1970 <= value.year <= 9900 or value.second or value.microsecond:
            raise ValueError("Select a local date and minute")
        return value


class Booking(Timing):
    kind: Literal["task", "study", "milestone"] = "task"
    repeat: Literal["once", "daily", "weekly", "monthly"] = "once"
    count: int = Field(default=1, ge=1, le=52, strict=True)

    @model_validator(mode="after")
    def valid_count(self):
        if (self.repeat == "once") != (self.count == 1):
            raise ValueError("Choose one occurrence or a series of 2–52")
        return self


class Window(Timing):
    days: int = Field(ge=1, le=31, strict=True)
    window_minutes: int = Field(ge=5, le=960, strict=True)

    @model_validator(mode="after")
    def fits(self):
        if self.window_minutes < self.minutes or self.start.hour*60 + self.start.minute + self.window_minutes > 1440:
            raise ValueError("Choose a window that fits within the day")
        return self


class TaskDeadline(BaseModel):
    deadline: datetime | None = None

    @field_validator("deadline")
    @classmethod
    def utc(cls, value):
        return value.astimezone(timezone.utc).replace(tzinfo=None) if value and value.tzinfo else value


class TaskCreate(TaskDeadline):
    text: str = Field(min_length=1, max_length=500)


class TaskUpdate(TaskDeadline):
    text: str | None = Field(None, min_length=1, max_length=500)
    completed: bool | None = None
