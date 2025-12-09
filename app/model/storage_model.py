from uuid import UUID

from pydantic import BaseModel


# Per evitare problemi JSON --> content base64 (stringa)
class FileUploadRequest(BaseModel):
    chat_id: UUID
    filename: str
    content_b64: str  # base64 del file


class FileUploadResponse(BaseModel):
    object_key: UUID
    filename: str


class FileDownloadResponse(BaseModel):
    object_key: UUID
    filename: str
    content_b64: str
