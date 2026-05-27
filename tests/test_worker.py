import pytest

from app.core.config import Settings
from app.models.document import DocumentStatus
from app.services.documents import content_hash
from app.services.worker import DocumentWorker
from tests.conftest import FakeCache, FakeLimiter, utc_now


@pytest.mark.asyncio
async def test_worker_claims_oldest_queued_document(fake_db):
    first = {
        "user_id": "u1",
        "title": "First",
        "content": "First content has enough words to satisfy validation.",
        "content_hash": "first",
        "status": DocumentStatus.queued.value,
        "summary": None,
        "error": None,
        "created_at": utc_now(),
        "updated_at": utc_now(),
    }
    second = {**first, "title": "Second", "content_hash": "second"}
    await fake_db.documents.insert_one(first)
    await fake_db.documents.insert_one(second)
    worker = DocumentWorker(fake_db, FakeLimiter(), FakeCache(), Settings())

    claimed = await worker.claim_next_document()

    assert claimed["title"] == "First"
    assert claimed["status"] == DocumentStatus.processing


@pytest.mark.asyncio
async def test_worker_completes_document_and_releases_slot(fake_db, monkeypatch):
    content = "The service creates useful summaries. It also counts words accurately."
    result = await fake_db.documents.insert_one(
        {
            "user_id": "u1",
            "title": "Doc",
            "content": content,
            "content_hash": content_hash(content),
            "status": DocumentStatus.processing.value,
            "summary": None,
            "error": None,
            "created_at": utc_now(),
            "updated_at": utc_now(),
        }
    )
    document = await fake_db.documents.find_one({"_id": result.inserted_id})
    limiter = FakeLimiter()
    cache = FakeCache()
    settings = Settings(
        worker_min_processing_seconds=0,
        worker_max_processing_seconds=0,
        worker_failure_rate=0,
    )
    monkeypatch.setattr("app.services.worker.random.random", lambda: 1.0)
    worker = DocumentWorker(fake_db, limiter, cache, settings)

    await worker.process_document(document)

    updated = await fake_db.documents.find_one({"_id": result.inserted_id})
    assert updated["status"] == DocumentStatus.completed
    assert updated["summary"]["word_count"] == 10
    assert limiter.released == ["u1"]
    assert await cache.get("u1", content_hash(content)) == updated["summary"]

