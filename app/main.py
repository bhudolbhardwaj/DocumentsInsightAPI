from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.routes import router
from app.core.config import get_settings
from app.core.logging import configure_logging
from app.db.mongo import create_mongo_client, get_database
from app.db.redis import create_redis_client


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    configure_logging(settings.log_level)
    mongo_client = create_mongo_client(settings)
    redis = create_redis_client(settings)

    app.state.mongo_client = mongo_client
    app.state.mongo_db = await get_database(mongo_client, settings)
    app.state.redis = redis

    yield

    await redis.aclose()
    mongo_client.close()


app = FastAPI(title=get_settings().app_name, lifespan=lifespan)
app.include_router(router)

