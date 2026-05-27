# Document Insights API

Backend take-home assessment implementation using Python 3.11, FastAPI, MongoDB, Redis, and Docker Compose.

## What It Does

- `POST /documents` validates and stores a document with `queued` status.
- A separate worker claims queued documents atomically, marks them `processing`, waits 10-30 seconds, then writes a mock structured summary.
- About 10% of jobs fail by default so failure states and active-job cleanup are exercised.
- Each user can have at most 3 active `queued` or `processing` documents.
- Completed summaries are cached in Redis by `user_id + content_hash`, so repeat submissions for the same user/content return `completed` immediately.
- `GET /documents/{document_id}` polls status and returns summary/error when available.
- `GET /users/{user_id}/documents` lists a user's documents with pagination and optional status filtering.
- `GET /health` checks MongoDB and Redis connectivity.

## Run Locally

```bash
docker compose up --build
```

The API is available at `http://localhost:8000`.

Interactive docs are available at `http://localhost:8000/docs`.

## Example Request

```bash
curl -X POST http://localhost:8000/documents \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "user-123",
    "title": "Quarterly Notes",
    "content": "The team processed more documents this quarter. Latency stayed stable because queued work was handled by background workers."
  }'
```

## Design Notes

MongoDB stores the durable document record. The document collection indexes `user_id + status` for user listings, `status + created_at` for worker polling, and `user_id + content_hash` for duplicate lookup and future optimization.

Redis is used for two separate concerns:

- Active job counters: `active_jobs:{user_id}` is incremented before queueing and released by the worker on success or failure. The counter has a TTL so abandoned jobs do not block a user forever.
- Summary cache: `summary:{user_id}:{content_hash}` stores completed summaries with a configurable TTL.

The worker claims work with `find_one_and_update` from `queued` to `processing`, sorted by `created_at`. That makes concurrent workers safe because only one worker can transition a document out of the queue.

Redis failures are handled differently by concern. Cache failures degrade to normal processing. Rate-limiter failures are logged and allowed through; in a stricter production environment I would make this fail closed or put it behind a feature flag.

## Tests

Install dependencies and run:

```bash
python -m pip install -r requirements-dev.txt
pytest
```

The tests use in-memory fakes for MongoDB and Redis so they run quickly and do not require Docker.

## Environment Variables

See `.env.example` for all supported settings. Docker Compose uses it by default so the stack can start with one command; copy it to your deployment environment's real env file when needed.

Important knobs:

- `ACTIVE_JOB_LIMIT`
- `SUMMARY_CACHE_TTL_SECONDS`
- `WORKER_CONCURRENCY`
- `WORKER_MIN_PROCESSING_SECONDS`
- `WORKER_MAX_PROCESSING_SECONDS`
- `WORKER_FAILURE_RATE`

## What I Would Improve With More Time

- Add an integration test suite that starts MongoDB and Redis with Docker and exercises the real API via `httpx.AsyncClient`.
- Add retry attempts with exponential backoff and a final dead-letter status.
- Add stronger concurrent duplicate handling so two identical submissions racing before the first summary completes can share one job.
- Add OpenTelemetry traces and request IDs for easier production debugging.
