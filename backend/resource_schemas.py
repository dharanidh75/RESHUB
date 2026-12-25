from datetime import datetime
from urllib.parse import urlsplit
from pydantic import BaseModel, ConfigDict, Field, field_validator


class ResourceView(BaseModel):
    id: int
    filename: str
    indexed: bool | None
    uploaded_at: str


class DriveFileLink(BaseModel):
    external_id: str = Field(min_length=1, max_length=255)
    name: str = Field(min_length=1, max_length=255)
    mime_type: str = Field(max_length=100)
    url: str = Field(max_length=1000)

    @field_validator("url")
    @classmethod
    def valid_url(cls, value):
        parsed = urlsplit(value)
        if parsed.scheme != "https" or not parsed.hostname or parsed.username is not None:
            raise ValueError("Expected an HTTPS URL")
        return value


class DriveView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    folder_id: int
    external_id: str
    provider: str
    name: str
    mime_type: str | None
    url: str | None
    created_at: datetime | None
