"""SQLite database layer for Kettle."""
from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from kettle.models import Job, JobStatus

DEFAULT_DB = str(Path.home() / ".kettle" / "kettle.db")


def _ensure_dir(db_path: str) -> None:
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)


def get_connection(db_path: str = DEFAULT_DB) -> sqlite3.Connection:
    """Get a SQLite connection with WAL mode."""
    _ensure_dir(db_path)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA busy_timeout=5000")
    return conn


def init_db(db_path: str = DEFAULT_DB) -> sqlite3.Connection:
    """Initialize the database schema and return connection."""
    conn = get_connection(db_path)
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS jobs (
            id TEXT PRIMARY KEY,
            queue TEXT NOT NULL DEFAULT 'default',
            payload TEXT NOT NULL DEFAULT '{}',
            status TEXT NOT NULL DEFAULT 'pending',
            priority INTEGER NOT NULL DEFAULT 0,
            attempts INTEGER NOT NULL DEFAULT 0,
            max_retries INTEGER NOT NULL DEFAULT 3,
            created_at TEXT NOT NULL,
            run_at TEXT,
            started_at TEXT,
            completed_at TEXT,
            error TEXT,
            result TEXT
        );
        CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs(status);
        CREATE INDEX IF NOT EXISTS idx_jobs_queue ON jobs(queue);
        CREATE INDEX IF NOT EXISTS idx_jobs_run_at ON jobs(run_at);
        CREATE INDEX IF NOT EXISTS idx_jobs_queue_status ON jobs(queue, status);
    """)
    conn.commit()
    return conn


def _row_to_job(row: sqlite3.Row) -> Job:
    """Convert a SQLite row to a Job model."""
    import json

    d = dict(row)
    d["payload"] = json.loads(d.get("payload") or "{}")
    d["result"] = json.loads(d["result"]) if d.get("result") else None
    d["status"] = JobStatus(d["status"])
    for field in ("created_at", "run_at", "started_at", "completed_at"):
        if d.get(field):
            d[field] = datetime.fromisoformat(d[field])
        else:
            d[field] = None
    return Job(**d)


def _dt_to_str(dt: Optional[datetime]) -> Optional[str]:
    if dt is None:
        return None
    return dt.isoformat()


def insert_job(conn: sqlite3.Connection, job: Job) -> Job:
    """Insert a new job."""
    import json

    conn.execute(
        """INSERT INTO jobs (id, queue, payload, status, priority, attempts,
           max_retries, created_at, run_at, started_at, completed_at, error, result)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            job.id,
            job.queue,
            json.dumps(job.payload),
            job.status.value,
            job.priority,
            job.attempts,
            job.max_retries,
            _dt_to_str(job.created_at),
            _dt_to_str(job.run_at),
            _dt_to_str(job.started_at),
            _dt_to_str(job.completed_at),
            job.error,
            json.dumps(job.result) if job.result else None,
        ),
    )
    conn.commit()
    return job


def get_job(conn: sqlite3.Connection, job_id: str) -> Optional[Job]:
    """Fetch a single job by ID."""
    row = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
    if row is None:
        return None
    return _row_to_job(row)


def update_job_status(
    conn: sqlite3.Connection,
    job_id: str,
    status: JobStatus,
    error: Optional[str] = None,
    result: Optional[dict] = None,
    started_at: Optional[datetime] = None,
    completed_at: Optional[datetime] = None,
) -> Optional[Job]:
    """Update a job's status and related fields."""
    import json

    sets = ["status = ?"]
    params: list = [status.value]

    if error is not None:
        sets.append("error = ?")
        params.append(error)
    if result is not None:
        sets.append("result = ?")
        params.append(json.dumps(result))
    if started_at is not None:
        sets.append("started_at = ?")
        params.append(_dt_to_str(started_at))
    if completed_at is not None:
        sets.append("completed_at = ?")
        params.append(_dt_to_str(completed_at))

    params.append(job_id)
    conn.execute(f"UPDATE jobs SET {', '.join(sets)} WHERE id = ?", params)
    conn.commit()
    return get_job(conn, job_id)


def increment_attempts(conn: sqlite3.Connection, job_id: str) -> None:
    """Increment the attempts counter."""
    conn.execute("UPDATE jobs SET attempts = attempts + 1 WHERE id = ?", (job_id,))
    conn.commit()


def claim_pending_jobs(
    conn: sqlite3.Connection,
    queue: str = "default",
    limit: int = 1,
    now: Optional[datetime] = None,
) -> list[Job]:
    """Claim pending jobs by moving them to RUNNING status. Returns claimed jobs."""
    if now is None:
        now = datetime.now(timezone.utc)

    rows = conn.execute(
        """SELECT * FROM jobs
           WHERE status = 'pending' AND queue = ? AND (run_at IS NULL OR run_at <= ?)
           ORDER BY priority DESC, created_at ASC
           LIMIT ?""",
        (queue, _dt_to_str(now), limit),
    ).fetchall()

    jobs = [_row_to_job(r) for r in rows]
    for job in jobs:
        conn.execute(
            "UPDATE jobs SET status = 'running', started_at = ? WHERE id = ?",
            (_dt_to_str(now), job.id),
        )
        increment_attempts(conn, job.id)
    conn.commit()
    # Re-fetch to get updated state
    return [get_job(conn, j.id) for j in jobs]


def list_jobs(
    conn: sqlite3.Connection,
    queue: Optional[str] = None,
    status: Optional[JobStatus] = None,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[Job], int]:
    """List jobs with optional filters. Returns (jobs, total_count)."""
    where_parts = []
    params: list = []

    if queue:
        where_parts.append("queue = ?")
        params.append(queue)
    if status:
        where_parts.append("status = ?")
        params.append(status.value)

    where = f"WHERE {' AND '.join(where_parts)}" if where_parts else ""

    total = conn.execute(f"SELECT COUNT(*) FROM jobs {where}", params).fetchone()[0]

    rows = conn.execute(
        f"SELECT * FROM jobs {where} ORDER BY created_at DESC LIMIT ? OFFSET ?",
        params + [limit, offset],
    ).fetchall()

    return [_row_to_job(r) for r in rows], total


def get_queue_stats(conn: sqlite3.Connection) -> dict[str, dict[str, int]]:
    """Get per-queue statistics."""
    rows = conn.execute(
        """SELECT queue, status, COUNT(*) as cnt FROM jobs GROUP BY queue, status"""
    ).fetchall()

    stats: dict[str, dict[str, int]] = {}
    for row in rows:
        q = row["queue"]
        if q not in stats:
            stats[q] = {"pending": 0, "running": 0, "completed": 0, "failed": 0, "dead": 0, "total": 0}
        stats[q][row["status"]] = row["cnt"]
        stats[q]["total"] += row["cnt"]

    return stats


def purge_completed(conn: sqlite3.Connection, queue: Optional[str] = None) -> int:
    """Delete completed jobs. Returns count deleted."""
    if queue:
        cursor = conn.execute("DELETE FROM jobs WHERE status = 'completed' AND queue = ?", (queue,))
    else:
        cursor = conn.execute("DELETE FROM jobs WHERE status = 'completed'")
    conn.commit()
    return cursor.rowcount


def retry_dead_letters(conn: sqlite3.Connection, queue: Optional[str] = None) -> int:
    """Move dead-letter jobs back to pending. Returns count retried."""
    now = datetime.now(timezone.utc)
    if queue:
        cursor = conn.execute(
            "UPDATE jobs SET status = 'pending', attempts = 0, error = NULL, run_at = ? WHERE status = 'dead' AND queue = ?",
            (_dt_to_str(now), queue),
        )
    else:
        cursor = conn.execute(
            "UPDATE jobs SET status = 'pending', attempts = 0, error = NULL, run_at = ? WHERE status = 'dead'",
            (_dt_to_str(now),),
        )
    conn.commit()
    return cursor.rowcount


def delete_job(conn: sqlite3.Connection, job_id: str) -> bool:
    """Delete a job by ID."""
    cursor = conn.execute("DELETE FROM jobs WHERE id = ?", (job_id,))
    conn.commit()
    return cursor.rowcount > 0
