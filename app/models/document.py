from datetime import datetime, timezone
from enum import StrEnum
from typing import Any

from bson import ObjectId
from pydantic import BaseModel, ConfigDict, Field, field_validator


class DocumentStatus(StrEnum):
    queued = "queued"
    processing = "processing"
    completed = "completed"
    failed = "failed"


class DocumentCreate(BaseModel):
    user_id: str = Field(..., min_length=1, max_length=128)
    title: str = Field(..., min_length=1, max_length=256)
    content: str = Field(..., min_length=20, max_length=200_000)

    @field_validator("user_id", "title", "content")
    @classmethod
    def strip_text(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("must not be blank")
        return stripped


class Summary(BaseModel):
    short_summary: str
    word_count: int
    key_points: list[str]


class DocumentSubmitted(BaseModel):
    document_id: str
    status: DocumentStatus


class DocumentOut(BaseModel):
    document_id: str
    user_id: str
    title: str
    status: DocumentStatus
    summary: Summary | None = None
    error: str | None = None
    created_at: datetime
    updated_at: datetime


class PaginatedDocuments(BaseModel):
    items: list[DocumentOut]
    page: int
    page_size: int
    total: int


class MongoDocument(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True)

    id: ObjectId | None = Field(default=None, alias="_id")
    user_id: str
    title: str
    content: str
    content_hash: str
    status: DocumentStatus
    summary: dict[str, Any] | None = None
    error: str | None = None
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )
    updated_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )


def mongo_to_document_out(document: dict[str, Any]) -> DocumentOut:
    return DocumentOut(
        document_id=str(document["_id"]),
        user_id=document["user_id"],
        title=document["title"],
        status=DocumentStatus(document["status"]),
        summary=Summary.model_validate(document["summary"])
        if document.get("summary")
        else None,
        error=document.get("error"),
        created_at=document["created_at"],
        updated_at=document["updated_at"],
    )

