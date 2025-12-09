import logging
from contextlib import asynccontextmanager
from logging.config import dictConfig

import redis.asyncio as aioredis
from app.service.storage_service import StorageService
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from minio import Minio
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine, AsyncEngine

from app.api.v1.routes import router as api_router
from app.core.config import settings
from app.entity.base_orm import Base
from app.repository.storage_repository import StorageRepository

LOG_CONFIG = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"default": {"format": "%(asctime)s %(levelname)s %(name)s: %(message)s"}},
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "default"}},
    "root": {"level": settings.LOG_LEVEL.upper(), "handlers": ["console"]},
}
dictConfig(LOG_CONFIG)
logger = logging.getLogger(settings.APP_NAME)


@asynccontextmanager
async def lifespan(ls_app: FastAPI):
    ls_app.state._clients = {}

    # DB init
    try:
        logger.info("STR: db engine initialization")
        engine: AsyncEngine = create_async_engine(settings.BASE_DATABASE_URL, future=True)
        ls_app.state._clients["db_engine"] = engine
        # Health check
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        logger.info("STR: db engine reachable")
        # Creating schema
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        logger.info(": schema created")
        logger.info("STR: db engine initialized")
    except Exception as e:
        logger.error("STR: db init failed: %s", e)
        ls_app.state._clients["db_engine"] = None

    # Redis init
    try:
        logger.info("STR: redis client initialization")
        ls_app.state._clients["redis"] = aioredis.from_url(settings.REDIS_URL)
        logger.info("STR: redis client initialized")
    except Exception as e:
        logger.warning("STR: redis init failed: %s", e)
        ls_app.state._clients["redis"] = None

    # MinIO init + bucket ensure
    try:
        minio_client = Minio(
            endpoint=settings.MINIO_ENDPOINT,
            access_key=settings.MINIO_ACCESS_KEY,
            secret_key=settings.MINIO_SECRET_KEY,
            secure=settings.MINIO_SECURE,
        )
        ls_app.state._clients["minio"] = minio_client
        ls_app.state._clients["minio_bucket"] = settings.MINIO_BUCKET
        # ensure bucket exists
        repo = StorageRepository(ls_app.state._clients["db_engine"]) if ls_app.state._clients["db_engine"] else None
        service = StorageService(repo, minio_client, settings.MINIO_BUCKET)
        await service.ensure_bucket()
        logger.info("STR: minio client initialized and bucket ensured")
    except Exception as e:
        logger.error("STR: minio init failed: %s", e)
        ls_app.state._clients["minio"] = None
        ls_app.state._clients["minio_bucket"] = None

    try:
        yield
    finally:
        # close redis
        redis_client = ls_app.state._clients.get("redis")
        if redis_client:
            try:
                await redis_client.close()
                await redis_client.connection_pool.disconnect()
            except Exception:
                pass
        # dispose db
        engine = ls_app.state._clients.get("db_engine")
        if engine:
            await engine.dispose()
        logger.info("STR shutdown: clients closed")


def create_app() -> FastAPI:
    app = FastAPI(title=settings.APP_NAME, lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"] if settings.ENV != "production" else [],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(api_router, prefix="/api/v1")
    return app


app = create_app()

if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.main:app", host=settings.HOST, port=settings.PORT, reload=settings.UVICORN_RELOAD)
