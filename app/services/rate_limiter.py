import logging

from redis.asyncio import Redis
from redis.exceptions import RedisError

logger = logging.getLogger(__name__)

ACQUIRE_SCRIPT = """
local current = tonumber(redis.call("GET", KEYS[1]) or "0")
local limit = tonumber(ARGV[1])
local ttl = tonumber(ARGV[2])
if current >= limit then
    return 0
end
current = redis.call("INCR", KEYS[1])
redis.call("EXPIRE", KEYS[1], ttl)
return current
"""


class ActiveJobLimiter:
    def __init__(self, redis: Redis, limit: int, ttl_seconds: int) -> None:
        self.redis = redis
        self.limit = limit
        self.ttl_seconds = ttl_seconds

    @staticmethod
    def key(user_id: str) -> str:
        return f"active_jobs:{user_id}"

    async def acquire(self, user_id: str) -> bool:
        try:
            result = await self.redis.eval(
                ACQUIRE_SCRIPT,
                1,
                self.key(user_id),
                self.limit,
                self.ttl_seconds,
            )
            return int(result) > 0
        except RedisError:
            logger.warning("rate_limiter_unavailable_allowing_request", exc_info=True)
            return True

    async def release(self, user_id: str) -> None:
        try:
            key = self.key(user_id)
            value = await self.redis.decr(key)
            if int(value) <= 0:
                await self.redis.delete(key)
        except RedisError:
            logger.warning("rate_limiter_release_failed", exc_info=True)

