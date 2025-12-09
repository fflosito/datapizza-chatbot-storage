import logging
import uuid

from fastapi import APIRouter, Depends
from sqlalchemy import text

from app.model.storage_model import FileUploadRequest, FileUploadResponse, FileDownloadResponse
from app.repository.storage_repository import StorageRepository
from app.service.storage_service import StorageService
from app.util.request_deps import get_db_engine, get_redis, get_minio

logging.basicConfig(
    level=logging.DEBUG,
    format="%(asctime)s - %(levelname)s - %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    filemode="a"
)

router = APIRouter()


@router.post("/upload", response_model=FileUploadResponse)
async def upload_file(req: FileUploadRequest, db_engine=Depends(get_db_engine), minio_pair=Depends(get_minio)):
    repo = StorageRepository(db_engine)
    minio_client, bucket = minio_pair
    service = StorageService(repo, minio_client, bucket)
    return await service.upload_file(req)


@router.get("/download/{object_key}", response_model=FileDownloadResponse)
async def download_file(object_key: str, db_engine=Depends(get_db_engine), minio_pair=Depends(get_minio)):
    repo = StorageRepository(db_engine)
    minio_client, bucket = minio_pair
    service = StorageService(repo, minio_client, bucket)
    return await service.download_file(uuid.UUID(object_key))


@router.get("/uploads")
async def list_uploads(db_engine=Depends(get_db_engine)):
    repo = StorageRepository(db_engine)
    return await repo.list_uploads()


@router.get("/health")
async def health(db_engine=Depends(get_db_engine), redis_client=Depends(get_redis), minio_pair=Depends(get_minio)):
    status = {"app": "ok", "db": "unknown", "redis": "unknown", "minio": "unknown"}
    try:
        async with db_engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        status["db"] = "ok"
    except Exception as e:
        logging.error("DB: db engine connect failed: %s", e)
        status["db"] = "fail"
    if redis_client:
        try:
            status["redis"] = "ok" if await redis_client.ping() else "fail"
        except Exception as e:
            logging.error("REDIS: redis client ping failed: %s", e)
            status["redis"] = "fail"
    minio_client, bucket = minio_pair
    try:
        status["minio"] = "ok" if minio_client.bucket_exists(bucket) else "fail"
    except Exception as e:
        logging.error("MINIO: minio client check failed: %s", e)
        status["minio"] = "fail"
    return status
