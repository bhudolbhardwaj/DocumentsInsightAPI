from fastapi import APIRouter, Depends, Query, Request, Response, status

from app.models.document import (
    DocumentCreate,
    DocumentOut,
    DocumentStatus,
    DocumentSubmitted,
    PaginatedDocuments,
)
from app.services.documents import DocumentService
from app.api.dependencies import get_document_service

router = APIRouter()


@router.post(
    "/documents",
    response_model=DocumentSubmitted,
    status_code=status.HTTP_201_CREATED,
)
async def submit_document(
    payload: DocumentCreate,
    service: DocumentService = Depends(get_document_service),
) -> DocumentSubmitted:
    return await service.submit_document(payload)


@router.get("/documents/{document_id}", response_model=DocumentOut)
async def get_document(
    document_id: str,
    service: DocumentService = Depends(get_document_service),
) -> DocumentOut:
    return await service.get_document(document_id)


@router.get("/users/{user_id}/documents", response_model=PaginatedDocuments)
async def list_user_documents(
    user_id: str,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    status_filter: DocumentStatus | None = Query(default=None, alias="status"),
    service: DocumentService = Depends(get_document_service),
) -> PaginatedDocuments:
    return await service.list_user_documents(user_id, page, page_size, status_filter)


@router.get("/health")
async def health(request: Request, response: Response) -> dict[str, str]:
    checks = {"status": "ok", "mongo": "ok", "redis": "ok"}
    try:
        await request.app.state.mongo_db.command("ping")
    except Exception:
        checks["status"] = "degraded"
        checks["mongo"] = "unavailable"

    try:
        await request.app.state.redis.ping()
    except Exception:
        checks["status"] = "degraded"
        checks["redis"] = "unavailable"

    if checks["status"] != "ok":
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return checks

