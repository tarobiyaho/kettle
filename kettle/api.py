"""FastAPI REST API for Kettle."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import HTMLResponse

from kettle.db import (
    delete_job,
    get_connection,
    get_job,
    get_queue_stats,
    init_db,
    list_jobs,
    purge_completed,
    retry_dead_letters,
    DEFAULT_DB,
)
from kettle.models import (
    EnqueueRequest,
    Job,
    JobListResponse,
    JobStatus,
    QueueStats,
    RetryResponse,
    StatsResponse,
)
from kettle.queue import enqueue, retry_job

app = FastAPI(title="Kettle", description="Lightweight job queue with retries")


def _get_conn():
    return get_connection(DEFAULT_DB)


@app.on_event("startup")
def startup():
    init_db(DEFAULT_DB)


@app.post("/api/enqueue", response_model=Job)
def api_enqueue(req: EnqueueRequest):
    """Enqueue a new job."""
    conn = _get_conn()
    try:
        return enqueue(conn, req)
    finally:
        conn.close()


@app.get("/api/jobs", response_model=JobListResponse)
def api_list_jobs(
    queue: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
):
    """List jobs with optional filters."""
    conn = _get_conn()
    try:
        st = JobStatus(status) if status else None
        jobs, total = list_jobs(conn, queue=queue, status=st, limit=limit, offset=offset)
        return JobListResponse(jobs=jobs, total=total, queue=queue)
    finally:
        conn.close()


@app.get("/api/jobs/{job_id}", response_model=Job)
def api_get_job(job_id: str):
    """Get a single job by ID."""
    conn = _get_conn()
    try:
        job = get_job(conn, job_id)
        if job is None:
            raise HTTPException(status_code=404, detail="Job not found")
        return job
    finally:
        conn.close()


@app.post("/api/jobs/{job_id}/retry", response_model=Job)
def api_retry_job(job_id: str):
    """Retry a failed or dead job."""
    conn = _get_conn()
    try:
        job = retry_job(conn, job_id)
        if job is None:
            raise HTTPException(status_code=404, detail="Job not found or not retryable")
        return job
    finally:
        conn.close()


@app.delete("/api/jobs/{job_id}")
def api_delete_job(job_id: str):
    """Delete a job."""
    conn = _get_conn()
    try:
        if not delete_job(conn, job_id):
            raise HTTPException(status_code=404, detail="Job not found")
        return {"deleted": True, "id": job_id}
    finally:
        conn.close()


@app.get("/api/stats", response_model=StatsResponse)
def api_stats():
    """Get queue statistics."""
    conn = _get_conn()
    try:
        raw = get_queue_stats(conn)
        queues = []
        totals = {"pending": 0, "running": 0, "completed": 0, "failed": 0, "dead": 0, "total": 0}
        for name, s in raw.items():
            queues.append(QueueStats(name=name, **s))
            for k in totals:
                totals[k] += s.get(k, 0)
        return StatsResponse(queues=queues, totals=QueueStats(name="ALL", **totals))
    finally:
        conn.close()


@app.post("/api/purge", response_model=RetryResponse)
def api_purge(queue: Optional[str] = Query(None)):
    """Purge completed jobs."""
    conn = _get_conn()
    try:
        count = purge_completed(conn, queue)
        return RetryResponse(retried=count, message=f"Purged {count} completed jobs")
    finally:
        conn.close()


@app.post("/api/retry-dead", response_model=RetryResponse)
def api_retry_dead(queue: Optional[str] = Query(None)):
    """Retry all dead-letter jobs."""
    conn = _get_conn()
    try:
        count = retry_dead_letters(conn, queue)
        return RetryResponse(retried=count, message=f"Retried {count} dead-letter jobs")
    finally:
        conn.close()


# ── Health + Frontend ──────────────────────────────────────────────────

@app.get("/health")
def health():
    return {"status": "ok", "service": "kettle"}


TEMPLATE_DIR = Path(__file__).parent / "templates"


@app.get("/", response_class=HTMLResponse)
def index():
    html_path = TEMPLATE_DIR / "index.html"
    if not html_path.exists():
        return HTMLResponse("<h1>Kettle</h1><p>API at <a href='/docs'>/docs</a></p>")
    return HTMLResponse(content=html_path.read_text())
