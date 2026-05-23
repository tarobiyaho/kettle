"""High-level queue operations for Kettle."""
from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Optional

from kettle.db import (
    claim_pending_jobs,
    get_job,
    increment_attempts,
    insert_job,
    list_jobs,
    retry_dead_letters,
    update_job_status,
)
from kettle.models import EnqueueRequest, Job, JobStatus


def enqueue(conn: sqlite3.Connection, req: EnqueueRequest) -> Job:
    """Enqueue a new job with optional delay."""
    now = datetime.now(timezone.utc)
    run_at = now + timedelta(seconds=req.delay_seconds) if req.delay_seconds > 0 else None

    job = Job(
        queue=req.queue,
        payload=req.payload,
        priority=req.priority,
        max_retries=req.max_retries,
        created_at=now,
        run_at=run_at,
        status=JobStatus.PENDING,
    )
    return insert_job(conn, job)


def dequeue(conn: sqlite3.Connection, queue: str = "default", limit: int = 1) -> list[Job]:
    """Claim pending jobs from the queue."""
    return claim_pending_jobs(conn, queue=queue, limit=limit)


def ack(conn: sqlite3.Connection, job_id: str, result: Optional[dict[str, Any]] = None) -> Optional[Job]:
    """Acknowledge a job as completed."""
    now = datetime.now(timezone.utc)
    return update_job_status(conn, job_id, JobStatus.COMPLETED, result=result, completed_at=now)


def nack(
    conn: sqlite3.Connection,
    job_id: str,
    error: Optional[str] = None,
    requeue: bool = True,
    backoff_base: float = 2.0,
) -> Optional[Job]:
    """Negative-acknowledge a job. Requeues with backoff or moves to dead-letter."""
    job = get_job(conn, job_id)
    if job is None:
        return None

    now = datetime.now(timezone.utc)

    if requeue and job.attempts < job.max_retries:
        # Exponential backoff: base^attempts seconds
        delay = backoff_base ** job.attempts
        run_at = now + timedelta(seconds=delay)
        # Reset to pending with future run_at
        update_job_status(conn, job_id, JobStatus.PENDING, error=error)
        conn.execute("UPDATE jobs SET run_at = ? WHERE id = ?", (run_at.isoformat(), job_id))
        conn.commit()
        return get_job(conn, job_id)
    else:
        # Move to dead-letter queue
        return update_job_status(conn, job_id, JobStatus.DEAD, error=error, completed_at=now)


def retry_job(conn: sqlite3.Connection, job_id: str) -> Optional[Job]:
    """Retry a single failed/dead job by resetting it to pending."""
    job = get_job(conn, job_id)
    if job is None:
        return None
    if job.status not in (JobStatus.FAILED, JobStatus.DEAD):
        return None

    now = datetime.now(timezone.utc)
    conn.execute(
        "UPDATE jobs SET status = 'pending', attempts = 0, error = NULL, run_at = ? WHERE id = ?",
        (now.isoformat(), job_id),
    )
    conn.commit()
    return get_job(conn, job_id)


def process_job(
    conn: sqlite3.Connection,
    job: Job,
    handler: Callable[[dict[str, Any]], Any],
    backoff_base: float = 2.0,
) -> Job:
    """Process a single job with the given handler. Handles ack/nack automatically."""
    try:
        result = handler(job.payload)
        return ack(conn, job.id, result=result if isinstance(result, dict) else {"output": result})
    except Exception as exc:
        return nack(conn, job.id, error=str(exc), requeue=True, backoff_base=backoff_base)
