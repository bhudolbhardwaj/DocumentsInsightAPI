import hashlib
from datetime import datetime, timezone
from typing import Any

from bson import ObjectId
from fastapi import HTTPException, status
from motor.motor_asyncio import AsyncIOMotorDatabase
from pymongo import DESCENDING

from app.models.document import (
    DocumentCreate,
    DocumentOut,
    DocumentStatus,
    DocumentSubmitted,
    PaginatedDocuments,
    mongo_to_document_out,
)
from app.services.cache import SummaryCache
from app.services.rate_limiter import ActiveJobLimiter


def content_hash(content: str) -> str:
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


class DocumentService:
    def __init__(
        self,
        db: AsyncIOMotorDatabase,
        limiter: ActiveJobLimiter,
        cache: SummaryCache,
    ) -> None:
        self.db = db
        self.limiter = limiter
        self.cache = cache

    async def submit_document(self, payload: DocumentCreate) -> DocumentSubmitted:
        doc_hash = content_hash(payload.content)
        now = datetime.now(timezone.utc)
        cached_summary = await self.cache.get(payload.user_id, doc_hash)

        if cached_summary is not None:
            result = await self.db.documents.insert_one(
                {
                    "user_id": payload.user_id,
                    "title": payload.title,
                    "content": payload.content,
                    "content_hash": doc_hash,
                    "status": DocumentStatus.completed.value,
                    "summary": cached_summary,
                    "error": None,
                    "created_at": now,
                    "updated_at": now,
                }
            )
            return DocumentSubmitted(
                document_id=str(result.inserted_id),
                status=DocumentStatus.completed,
            )

        acquired = await self.limiter.acquire(payload.user_id)
        if not acquired:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="User has reached the active document processing limit.",
            )

        try:
            result = await self.db.documents.insert_one(
                {
                    "user_id": payload.user_id,
                    "title": payload.title,
                    "content": payload.content,
                    "content_hash": doc_hash,
                    "status": DocumentStatus.queued.value,
                    "summary": None,
                    "error": None,
                    "created_at": now,
                    "updated_at": now,
                }
            )
        except Exception:
            await self.limiter.release(payload.user_id)
            raise

        return DocumentSubmitted(
            document_id=str(result.inserted_id),
            status=DocumentStatus.queued,
        )

    async def get_document(self, document_id: str) -> DocumentOut:
        document = await self._find_by_id(document_id)
        return mongo_to_document_out(document)

    async def list_user_documents(
        self,
        user_id: str,
        page: int,
        page_size: int,
        status_filter: DocumentStatus | None,
    ) -> PaginatedDocuments:
        query: dict[str, Any] = {"user_id": user_id}
        if status_filter is not None:
            query["status"] = status_filter.value

        skip = (page - 1) * page_size
        total = await self.db.documents.count_documents(query)
        cursor = (
            self.db.documents.find(query)
            .sort("created_at", DESCENDING)
            .skip(skip)
            .limit(page_size)
        )
        items = [mongo_to_document_out(document) async for document in cursor]
        return PaginatedDocuments(
            items=items,
            page=page,
            page_size=page_size,
            total=total,
        )

    async def _find_by_id(self, document_id: str) -> dict[str, Any]:
        if not ObjectId.is_valid(document_id):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Document not found.",
            )
        document = await self.db.documents.find_one({"_id": ObjectId(document_id)})
        if document is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Document not found.",
            )
        return document

