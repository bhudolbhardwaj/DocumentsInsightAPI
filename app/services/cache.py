import json
import logging
from typing import Any

from redis.asyncio import Redis
from redis.exceptions import RedisError

logger = logging.getLogger(__name__)


class SummaryCache:
    def __init__(self, redis: Redis, ttl_seconds: int) -> None:
        self.redis = redis
        self.ttl_seconds = ttl_seconds

    @staticmethod
    def key(user_id: str, content_hash: str) -> str:
        return f"summary:{user_id}:{content_hash}"

    async def get(self, user_id: str, content_hash: str) -> dict[str, Any] | None:
        try:
            raw = await self.redis.get(self.key(user_id, content_hash))
        except RedisError:
            logger.warning("summary_cache_unavailable", exc_info=True)
            return None
        return json.loads(raw) if raw else None

    async def set(self, user_id: str, content_hash: str, summary: dict[str, Any]) -> None:
        try:
            await self.redis.setex(
                self.key(user_id, content_hash),
                self.ttl_seconds,
                json.dumps(summary),
            )
        except RedisError:
            logger.warning("summary_cache_write_failed", exc_info=True)

