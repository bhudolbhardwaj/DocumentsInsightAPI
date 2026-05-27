import pytest
from fastapi import HTTPException

from app.models.document import DocumentCreate, DocumentStatus
from app.services.documents import DocumentService, content_hash
from tests.conftest import FakeCache, FakeLimiter


@pytest.mark.asyncio
async def test_submit_document_queues_new_work(fake_db, document_payload):
    limiter = FakeLimiter()
    cache = FakeCache()
    service = DocumentService(fake_db, limiter, cache)

    result = await service.submit_document(DocumentCreate(**document_payload))

    assert result.status == DocumentStatus.queued
    stored = fake_db.documents.items[0]
    assert stored["status"] == DocumentStatus.queued
    assert stored["content_hash"] == content_hash(document_payload["content"])
    assert limiter.active[document_payload["user_id"]] == 1


@pytest.mark.asyncio
async def test_submit_document_uses_cached_summary(fake_db, document_payload):
    limiter = FakeLimiter()
    cache = FakeCache()
    summary = {
        "short_summary": "Already summarized.",
        "word_count": 2,
        "key_points": ["Already summarized."],
    }
    await cache.set(
        document_payload["user_id"],
        content_hash(document_payload["content"]),
        summary,
    )
    service = DocumentService(fake_db, limiter, cache)

    result = await service.submit_document(DocumentCreate(**document_payload))

    assert result.status == DocumentStatus.completed
    assert fake_db.documents.items[0]["summary"] == summary
    assert limiter.active == {}


@pytest.mark.asyncio
async def test_submit_document_rejects_when_active_limit_reached(
    fake_db, document_payload
):
    limiter = FakeLimiter(limit=0)
    service = DocumentService(fake_db, limiter, FakeCache())

    with pytest.raises(HTTPException) as exc:
        await service.submit_document(DocumentCreate(**document_payload))

    assert exc.value.status_code == 429
    assert fake_db.documents.items == []


@pytest.mark.asyncio
async def test_get_document_returns_404_for_invalid_id(fake_db):
    service = DocumentService(fake_db, FakeLimiter(), FakeCache())

    with pytest.raises(HTTPException) as exc:
        await service.get_document("not-an-object-id")

    assert exc.value.status_code == 404

