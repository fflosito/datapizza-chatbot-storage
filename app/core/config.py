import os
from pathlib import Path

from pydantic.v1 import BaseSettings, Field

ROOT = Path(__file__).resolve().parents[2]
_env_file = os.getenv("env_file")
_env = os.getenv("ENV")
if _env_file:
    env_path = ROOT / _env_file
elif _env:
    env_path = ROOT / (".env.dev" if _env == "development" else ".env")
else:
    env_path = ROOT / (".env.dev" if (ROOT / ".env.dev").exists() else ".env")


class Settings(BaseSettings):
    APP_NAME: str = Field("datapizza-chatbot-storage", env="APP_NAME")
    ENV: str = Field("no-env", env="ENV")
    HOST: str = Field("0.0.0.0", env="HOST")
    PORT: int = Field(8000, env="PORT")
    WORKERS: int = Field(1, env="WORKERS")
    UVICORN_RELOAD: bool = Field(False, env="UVICORN_RELOAD")
    BASE_DATABASE_URL: str = Field(
        "postgresql+asyncpg://user:password@localhost:5432/appdb",
        env="BASE_DATABASE_URL"
    )
    MINIO_ENDPOINT: str = Field("localhost:9000", env="MINIO_ENDPOINT")
    MINIO_ACCESS_KEY: str = Field("minio", env="MINIO_ACCESS_KEY")
    MINIO_SECRET_KEY: str = Field("minio123", env="MINIO_SECRET_KEY")
    MINIO_SECURE: bool = Field(False, env="MINIO_SECURE")
    MINIO_BUCKET: str = Field("appbucket", env="MINIO_BUCKET")
    REDIS_URL: str = Field("redis://localhost:6379/0", env="REDIS_URL")
    LOG_LEVEL: str = Field("debug", env="LOG_LEVEL")

    class Config:
        env_file = str(env_path)
        env_file_encoding = "utf-8"


settings = Settings()
