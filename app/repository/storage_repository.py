import uuid

from sqlalchemy import insert, select
from sqlalchemy.ext.asyncio import AsyncEngine

from app.entity.storage_entity import StorageLogORM


class StorageRepository:
    def __init__(self, engine: AsyncEngine):
        self.engine = engine

    async def log_upload(self, chat_id: uuid.UUID, filename: str, object_key: uuid.UUID):
        async with self.engine.begin() as conn:
            await conn.execute(
                insert(StorageLogORM).values(
                    id=uuid.uuid4(),
                    object_key=object_key,
                    chat_id=chat_id,
                    filename=filename
                )
            )

    async def list_uploads(self):
        async with self.engine.connect() as conn:
            result = await conn.execute(
                select(StorageLogORM.object_key, StorageLogORM.chat_id, StorageLogORM.filename)
            )
            rows = result.all()
            return [
                {"object_key": str(r[0]), "chat_id": str(r[1]), "filename": r[2]}
                for r in rows
            ]
