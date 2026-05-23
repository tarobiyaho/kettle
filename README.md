# Kettle

Lightweight job queue with at-least-once delivery, exponential backoff retries, dead-letter queue, and a real-time TUI monitor. Built on SQLite — zero external dependencies for storage.

## Why Kettle

Most job queue systems (Celery, BullMQ, Sidekiq) require Redis or RabbitMQ. Kettle gives you a durable queue backed by SQLite — a single file on disk. Perfect for:

- **Side projects** that need background jobs without infrastructure overhead
- **CLI tools** that batch-process work with retry logic
- **Prototyping** before scaling to a full broker

## Features

- **At-least-once delivery** — jobs are claimed and must be explicitly acknowledged
- **Exponential backoff retries** — configurable max retries, backoff base, dead-letter on exhaustion
- **Dead-letter queue** — failed jobs land in DLQ for inspection and manual retry
- **Priority support** — higher priority jobs are dequeued first
- **Delayed enqueue** — schedule jobs to become available after a delay
- **Worker pool** — concurrent job processing with configurable parallelism
- **Rich TUI monitor** — real-time dashboard showing queue stats and recent jobs
- **REST API** — full CRUD via FastAPI at `/api/*` with OpenAPI docs at `/docs`
- **CLI** — `kettle enqueue`, `kettle list`, `kettle stats`, `kettle monitor`, `kettle serve`
- **Purge** — clean up completed jobs to keep the DB lean

## Quick Start

```bash
pip install -e .

# Enqueue a job
kettle enqueue --queue emails --payload '{"to": "user@example.com", "subject": "Hello"}'

# List jobs
kettle list

# Show stats
kettle stats

# Launch TUI monitor
kettle monitor

# Start REST API on port 8090
kettle serve
```

## API

```bash
# Enqueue
curl -X POST http://localhost:8090/api/enqueue \
  -H "Content-Type: application/json" \
  -d '{"queue": "tasks", "payload": {"action": "build"}, "priority": 5}'

# List jobs
curl http://localhost:8090/api/jobs?queue=tasks

# Get stats
curl http://localhost:8090/api/stats

# Retry dead letters
curl -X POST http://localhost:8090/api/retry-dead

# Purge completed
curl -X POST http://localhost:8090/api/purge
```

## Architecture

```
kettle/
├── models.py      # Pydantic models (Job, EnqueueRequest, Stats)
├── db.py          # SQLite schema, CRUD operations
├── queue.py       # High-level queue logic (enqueue, dequeue, ack, nack)
├── worker.py      # Worker pool with concurrency control
├── cli.py         # Typer CLI
├── api.py         # FastAPI REST API
└── tui.py         # Rich TUI monitor
```

## Stack

- **Storage**: SQLite (WAL mode, zero config)
- **API**: FastAPI + Uvicorn
- **CLI**: Typer + Rich
- **TUI**: Rich Live layout
- **Models**: Pydantic v2

## Run Locally

```bash
git clone https://github.com/asbestos22/kettle.git
cd kettle
pip install -e .
kettle serve  # API at http://localhost:8090
```

## License

MIT
