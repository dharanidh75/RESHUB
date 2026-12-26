from pydantic import BaseModel, Field


class ProfileResponse(BaseModel):
    id: int
    name: str
    email: str
    profile_pic_url: str | None = None


class ProfileUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
