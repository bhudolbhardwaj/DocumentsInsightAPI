from fastapi import Request

from app.core.config import Settings, get_settings
from app.services.cache import SummaryCache
from app.services.documents import DocumentService
from app.services.rate_limiter import ActiveJobLimiter


def get_document_service(request: Request) -> DocumentService:
    settings: Settings = get_settings()
    limiter = ActiveJobLimiter(
        request.app.state.redis,
        settings.active_job_limit,
        settings.active_job_ttl_seconds,
    )
    cache = SummaryCache(
        request.app.state.redis,
        settings.summary_cache_ttl_seconds,
    )
    return DocumentService(request.app.state.mongo_db, limiter, cache)

