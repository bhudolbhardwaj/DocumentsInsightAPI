import asyncio

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.db.mongo import create_mongo_client, get_database
from app.db.redis import create_redis_client
from app.services.cache import SummaryCache
from app.services.rate_limiter import ActiveJobLimiter
from app.services.worker import DocumentWorker


async def main() -> None:
    settings = get_settings()
    configure_logging(settings.log_level)
    mongo_client = create_mongo_client(settings)
    redis = create_redis_client(settings)
    try:
        db = await get_database(mongo_client, settings)
        worker = DocumentWorker(
            db,
            ActiveJobLimiter(
                redis,
                settings.active_job_limit,
                settings.active_job_ttl_seconds,
            ),
            SummaryCache(redis, settings.summary_cache_ttl_seconds),
            settings,
        )
        await worker.run_forever()
    finally:
        await redis.aclose()
        mongo_client.close()


if __name__ == "__main__":
    asyncio.run(main())

