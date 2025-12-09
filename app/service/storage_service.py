# app/service/storage_service.py
import io
import uuid
import base64
from minio import Minio
from app.model.storage_model import FileUploadRequest, FileUploadResponse, FileDownloadResponse
from app.repository.storage_repository import StorageRepository

class StorageService:
    def __init__(self, repo: StorageRepository, minio_client: Minio, bucket: str):
        self.repo = repo
        self.minio = minio_client
        self.bucket = bucket

    async def ensure_bucket(self):
        if not self.minio.bucket_exists(self.bucket):
            self.minio.make_bucket(self.bucket)

    async def upload_file(self, req: FileUploadRequest) -> FileUploadResponse:
        object_key = uuid.uuid4()
        data = base64.b64decode(req.content_b64)
        data_stream = io.BytesIO(data)
        metadata = {
            "filename": req.filename,
            "chat_id": str(req.chat_id),
        }
        self.minio.put_object(
            bucket_name=self.bucket,
            object_name=str(object_key),
            data=data_stream,
            length=len(data),
            content_type="application/octet-stream",
            metadata=metadata,
        )
        await self.repo.log_upload(req.chat_id, req.filename, object_key)
        return FileUploadResponse(object_key=object_key, filename=req.filename)

    async def download_file(self, object_key: uuid.UUID) -> FileDownloadResponse:
        response = self.minio.get_object(self.bucket, str(object_key))
        try:
            content = response.read()
            # tenta di recuperare filename dai metadati; fallback a "unknown"
            # MinIO esporà metadati utente come x-amz-meta-filename
            filename = response.headers.get("x-amz-meta-filename") or "unknown"
        finally:
            response.close()
            response.release_conn()
        content_b64 = base64.b64encode(content).decode("utf-8")
        return FileDownloadResponse(object_key=object_key, filename=filename, content_b64=content_b64)
