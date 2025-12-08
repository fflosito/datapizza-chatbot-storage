import io
import logging
import uuid
from contextlib import asynccontextmanager
from logging.config import dictConfig

from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.responses import JSONResponse, StreamingResponse
from minio import Minio
from minio.error import S3Error

from app.core.config import settings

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
    logger.info("Storage lifespan startup: init MinIO client")
    ls_app.state._clients = {}
    # Create MinIO client (synchronous SDK)
    client = Minio(
        settings.MINIO_ENDPOINT,
        access_key=settings.MINIO_ACCESS_KEY,
        secret_key=settings.MINIO_SECRET_KEY,
        secure=settings.MINIO_SECURE,
    )
    ls_app.state._clients["minio"] = client
    # Ensure bucket exists for C-1
    bucket = "datapizza"
    try:
        if not client.bucket_exists(bucket):
            client.make_bucket(bucket)
    except Exception as e:
        logger.warning("MinIO bucket check/create failed: %s", e)
    try:
        yield
    finally:
        logger.info("Storage lifespan shutdown: nothing to close for MinIO sync client")


def create_app() -> FastAPI:
    ca_app = FastAPI(title=settings.APP_NAME, lifespan=lifespan)

    @ca_app.get("/health", response_class=JSONResponse)
    async def health():
        client: Minio = ca_app.state._clients.get("minio")
        try:
            # list buckets as health check
            _ = client.list_buckets()
            return JSONResponse(content={"status": {"app": "ok", "minio": "ok"}})
        except Exception:
            return JSONResponse(content={"status": {"app": "ok", "minio": "fail"}})

    @ca_app.post("/objects")
    async def upload_object(name: str = "unnamed", file: UploadFile = File(...)):
        client: Minio = ca_app.state._clients.get("minio")
        if not client:
            raise HTTPException(status_code=500, detail="MinIO client not initialized")
        object_id = str(uuid.uuid4())
        bucket = "datapizza"
        data = await file.read()
        try:
            client.put_object(bucket, object_id, io.BytesIO(data), length=len(data), content_type=file.content_type)
            return {"object_id": object_id, "bucket": bucket, "name": name}
        except S3Error as e:
            logger.error("MinIO put_object failed: %s", e)
            raise HTTPException(status_code=502, detail="MinIO upload failed")

    @ca_app.get("/objects/{object_id}")
    async def get_object(object_id: str):
        client: Minio = ca_app.state._clients.get("minio")
        bucket = "datapizza"
        try:
            response = client.get_object(bucket, object_id)
            data = response.read()
            return StreamingResponse(io.BytesIO(data), media_type="application/octet-stream")
        except S3Error:
            raise HTTPException(status_code=404, detail="Object not found")

    @ca_app.delete("/objects/{object_id}")
    async def delete_object(object_id: str):
        client: Minio = ca_app.state._clients.get("minio")
        bucket = "datapizza"
        try:
            client.remove_object(bucket, object_id)
            return {"deleted": object_id}
        except S3Error:
            raise HTTPException(status_code=404, detail="Object not found")

    return ca_app


app = create_app()

if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.main:app", host=settings.HOST, port=settings.PORT, reload=settings.UVICORN_RELOAD)
