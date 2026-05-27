import asyncio
import logging
import random
from datetime import datetime, timezone

from motor.motor_asyncio import AsyncIOMotorDatabase
from pymongo import ASCENDING, ReturnDocument

from app.core.config import Settings
from app.models.document import DocumentStatus
from app.services.cache import SummaryCache
from app.services.rate_limiter import ActiveJobLimiter
from app.services.summarizer import build_mock_summary

logger = logging.getLogger(__name__)


class DocumentWorker:
    def __init__(
        self,
        db: AsyncIOMotorDatabase,
        limiter: ActiveJobLimiter,
        cache: SummaryCache,
        settings: Settings,
    ) -> None:
        self.db = db
        self.limiter = limiter
        self.cache = cache
        self.settings = settings

    async def run_forever(self) -> None:
        tasks = [
            asyncio.create_task(self._loop(worker_id))
            for worker_id in range(self.settings.worker_concurrency)
        ]
        await asyncio.gather(*tasks)

    async def _loop(self, worker_id: int) -> None:
        logger.info("worker_started", extra={"worker_id": worker_id})
        while True:
            claimed = await self.claim_next_document()
            if claimed is None:
                await asyncio.sleep(self.settings.worker_poll_interval_seconds)
                continue
            await self.process_document(claimed)

    async def claim_next_document(self) -> dict | None:
        now = datetime.now(timezone.utc)
        return await self.db.documents.find_one_and_update(
            {"status": DocumentStatus.queued.value},
            {
                "$set": {
                    "status": DocumentStatus.processing.value,
                    "updated_at": now,
                }
            },
            sort=[("created_at", ASCENDING)],
            return_document=ReturnDocument.AFTER,
        )

    async def process_document(self, document: dict) -> None:
        document_id = str(document["_id"])
        user_id = document["user_id"]
        try:
            delay = random.uniform(
                self.settings.worker_min_processing_seconds,
                self.settings.worker_max_processing_seconds,
            )
            await asyncio.sleep(delay)

            if random.random() < self.settings.worker_failure_rate:
                raise RuntimeError("Simulated summarization failure.")

            summary = build_mock_summary(document["content"])
            await self.cache.set(user_id, document["content_hash"], summary)
            await self.db.documents.update_one(
                {"_id": document["_id"]},
                {
                    "$set": {
                        "status": DocumentStatus.completed.value,
                        "summary": summary,
                        "error": None,
                        "updated_at": datetime.now(timezone.utc),
                    }
                },
            )
            logger.info("document_completed", extra={"document_id": document_id})
        except Exception as exc:
            logger.exception(
                "document_processing_failed",
                extra={"document_id": document_id},
            )
            await self.db.documents.update_one(
                {"_id": document["_id"]},
                {
                    "$set": {
                        "status": DocumentStatus.failed.value,
                        "error": str(exc),
                        "updated_at": datetime.now(timezone.utc),
                    }
                },
            )
        finally:
            await self.limiter.release(user_id)

