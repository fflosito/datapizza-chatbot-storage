# Datapizza Chatbot – Storage Service (STR)

The **Storage Service (STR)** is a microservice within the Datapizza Chatbot architecture.  
Its primary responsibility is to manage **binary file storage** (upload and download) using **MinIO**.  
STR does not communicate directly with the Registry Service (REG). Instead, the **Backend Orchestrator (BE)** coordinates all flows between **Frontend (FE)**, **REG**, and **STR**.

---

## 📐 Architecture Overview

- **Frontend (FE)** → User interface, communicates only with BE.
- **Backend (BE)** → API Gateway and orchestrator, routes requests to REG and STR.
- **Registry (REG)** → Manages chats, messages, attachments metadata, and events.
- **Storage (STR)** → Handles binary file storage on MinIO.
- **Postgres** → Persists STR upload logs for audit and correlation.
- **Redis** → Provides caching and operational support.

### Boundaries
- STR manages **files only** (upload/download).
- REG manages **metadata only** (chat, message, attachment records).
- BE orchestrates flows between REG and STR.
- STR never communicates directly with REG.

---

## 🔄 Operational Flows

### Upload File
1. **FE → BE → STR**: `POST /api/v1/upload` with `chat_id`, `filename`, `content_b64`.
2. STR:
    - Generates a unique `object_key` (UUID).
    - Stores the file in MinIO with metadata (`filename`, `chat_id`).
    - Logs the upload in Postgres (`chat_id`, `filename`, `object_key`).
3. STR returns `object_key` + `filename` to BE.
4. **BE → REG**: Registers attachment metadata (`chat_id`, `object_key`, `filename`).

### Download File
1. **FE → BE → STR**: `GET /api/v1/download/{object_key}`.
2. STR retrieves the file from MinIO and metadata (`filename`).
3. STR returns `content_b64` + `filename` to BE.

### Health Check
- **DB**: `SELECT 1`
- **Redis**: `PING`
- **MinIO**: bucket existence check

---

## ⚙️ Technology Stack

- **FastAPI** – Web framework with automatic OpenAPI/Swagger docs.
- **SQLAlchemy (async)** – ORM for Postgres.
- **asyncpg** – Async Postgres driver.
- **redis.asyncio** – Redis client.
- **MinIO Python SDK** – Official SDK for S3‑compatible storage.
- **Pydantic** – Data validation and serialization.

---

## 📚 API Endpoints

### File Operations
- `POST /api/v1/upload`  
  Upload a file (base64 encoded). Returns `object_key` and `filename`.

- `GET /api/v1/download/{object_key}`  
  Download a file by `object_key`. Returns base64 content and filename.

- `GET /api/v1/uploads`  
  List all uploaded files (audit log).

### Health
- `GET /api/v1/health`  
  Returns status of app, DB, Redis, and MinIO.

### Documentation
- **Swagger UI:** `/docs`
- **ReDoc:** `/redoc`
- **OpenAPI JSON:** `/openapi.json`

---

## 🧩 Design Patterns

- **Separation of Concerns**
    - REG = metadata/events
    - STR = binary storage
    - BE = orchestration

- **API Gateway/Orchestrator**  
  BE is the single entry point for FE and coordinates flows.

- **Event‑Driven**  
  REG records events (chat_created, message_sent, attachment_registered).  
  STR maintains only operational logs.

- **Idempotency**  
  Guaranteed by BE/REG. STR uses UUID object keys for uniqueness.

- **Audit Logging**  
  STR logs uploads in Postgres with `chat_id`, `filename`, `object_key`.

---

## 🛠️ Configuration

Environment variables are managed via `.env` files.

### Example `.env` (production/compose)
```env
APP_NAME=datapizza-chatbot-storage
ENV=production
HOST=0.0.0.0
PORT=8000
WORKERS=2
UVICORN_RELOAD=false
BASE_DATABASE_URL=postgresql+asyncpg://user:password@db:5432/appdb
MINIO_ENDPOINT=minio:9000
MINIO_ACCESS_KEY=minio
MINIO_SECRET_KEY=minio123
MINIO_SECURE=false
MINIO_BUCKET=appbucket
REDIS_URL=redis://redis:6379/0
LOG_LEVEL=info
