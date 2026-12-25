from typing import Annotated
from pydantic import BaseModel, StringConstraints

FolderName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]


class FolderCreate(BaseModel):
    name: FolderName
    description: str | None = None


class FolderUpdate(BaseModel):
    name: FolderName | None = None
    description: str | None = None
    is_archived: bool | None = None


class FolderView(BaseModel):
    name: str
    description: str | None
    id: int
    is_archived: bool
    created_at: str

    @classmethod
    def from_row(cls, folder):
        return cls(id=folder.id, name=folder.name, description=folder.description,
                   is_archived=folder.is_archived, created_at=str(folder.created_at))
