import redis.asyncio as aioredis
from fastapi import Request, HTTPException
from sqlalchemy.ext.asyncio import AsyncEngine


def get_db_engine(request: Request) -> AsyncEngine:
    engine = request.app.state._clients.get("db_engine")
    if engine is None:
        raise HTTPException(status_code=503, detail="db engine not available")
    return engine


def get_redis(request: Request) -> aioredis.Redis | None:
    return request.app.state._clients.get("redis")


def get_minio(request: Request):
    client = request.app.state._clients.get("minio")
    bucket = request.app.state._clients.get("minio_bucket")
    if not client or not bucket:
        raise HTTPException(status_code=503, detail="minio client not available")
    return client, bucket
