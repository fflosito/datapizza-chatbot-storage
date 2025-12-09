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
```

---

## 📝 Postmortem

During the development of the **Storage Service (STR)** several challenges and trade‑offs emerged.  
This section documents the difficulties encountered, known technical debt, limitations, advantages, migration issues, and the solutions adopted.

### Difficulties Encountered
- **MinIO SDK Usage:** Initial attempts to upload files passed raw `bytes` to `put_object`, which requires a file‑like object with `.read()`.  
  *Solution:* Wrapped data in `io.BytesIO` to satisfy the SDK requirements.
- **File Content Representation:** Direct binary payloads in JSON caused serialization issues.  
  *Solution:* Adopted base64 encoding (`content_b64`) for file content in API requests/responses.
- **Metadata Handling:** Needed to propagate `chat_id` and `filename` without creating coupling with REG.  
  *Solution:* Stored both as user metadata in MinIO objects (`x-amz-meta-*`) and in Postgres logs.
- **Bucket Initialization:** Ensuring the bucket existed at startup required explicit checks.  
  *Solution:* Added `ensure_bucket()` logic in service lifespan.

### Known Technical Debt
- **Migrations:** As with REG, Alembic integration was disabled due to async engine issues. Schema creation relies on `Base.metadata.create_all`.  
- **Error Handling:** Current implementation raises generic exceptions on MinIO failures; structured error codes and retries are deferred.  
- **Testing:** Unit and integration tests are minimal due to time constraints.  
- **Observability:** Limited metrics and tracing; only basic logging is implemented.

### Limitations
- **Schema Evolution:** Without Alembic, schema changes require manual intervention.  
- **File Size Constraints:** Base64 encoding increases payload size (~33% overhead). Suitable for small/medium files, but not optimal for large uploads.  
- **Streaming:** Current implementation loads entire file into memory; streaming support is deferred.  
- **Security:** Authentication relies on static MinIO credentials; rotation and secret management are not yet integrated.

### Advantages
- **Clear Boundaries:** STR strictly manages binary storage, ensuring separation of concerns.  
- **Compliance:** Architecture adheres to defined flows and boundaries (no direct REG communication, BE orchestrator).  
- **Auditability:** Uploads are logged in Postgres with `chat_id`, `filename`, and `object_key`.  
- **Simplicity:** Minimal, copy‑paste ready solution that is easy to understand and extend.  
- **Metadata Propagation:** `filename` and `chat_id` preserved in MinIO metadata for correlation.

### Migration Issues
- **Alembic Async Support:** Attempted integration with async engines caused deadlocks and timeouts.  
- **Fallback Strategy:** Adopted `Base.metadata.create_all` for deterministic schema creation during startup.  
- **Future Plan:** Re‑enable Alembic migrations once async support stabilizes or switch to sync migrations for production.

### Solutions Found
- **MinIO Uploads:** Corrected usage of `put_object` with `io.BytesIO`.  
- **Base64 Payloads:** Ensured JSON‑friendly file transfer.  
- **Metadata Storage:** Preserved `chat_id` and `filename` in both MinIO and DB logs.  
- **Bucket Management:** Added startup logic to verify and create bucket if missing.  
- **Health Checks:** Implemented `/health` endpoint verifying DB, Redis, and MinIO connectivity.  
- **Minimal Compliance:** Delivered a solution that is compliant, auditable, and ready for orchestration by BE, while deferring advanced features to future iterations.
