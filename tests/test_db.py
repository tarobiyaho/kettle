"""Tests for SQLite database layer."""
from datetime import datetime, timezone

from kettle.db import (
    claim_pending_jobs,
    delete_job,
    get_job,
    get_queue_stats,
    init_db,
    insert_job,
    list_jobs,
    purge_completed,
    retry_dead_letters,
    update_job_status,
)
from kettle.models import Job, JobStatus


def test_init_db_creates_tables(db_path):
    conn = init_db(db_path)
    tables = conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
    table_names = [t["name"] for t in tables]
    assert "jobs" in table_names
    conn.close()


def test_insert_and_get_job(conn):
    job = Job(queue="test", payload={"key": "value"}, priority=5)
    insert_job(conn, job)
    fetched = get_job(conn, job.id)
    assert fetched is not None
    assert fetched.id == job.id
    assert fetched.queue == "test"
    assert fetched.payload == {"key": "value"}
    assert fetched.priority == 5
    assert fetched.status == JobStatus.PENDING


def test_get_job_not_found(conn):
    assert get_job(conn, "nonexistent") is None


def test_update_job_status(conn):
    job = Job()
    insert_job(conn, job)
    now = datetime.now(timezone.utc)
    updated = update_job_status(conn, job.id, JobStatus.RUNNING, started_at=now)
    assert updated is not None
    assert updated.status == JobStatus.RUNNING
    assert updated.started_at is not None


def test_update_job_to_completed_with_result(conn):
    job = Job()
    insert_job(conn, job)
    now = datetime.now(timezone.utc)
    updated = update_job_status(conn, job.id, JobStatus.COMPLETED, result={"output": "ok"}, completed_at=now)
    assert updated.status == JobStatus.COMPLETED
    assert updated.result == {"output": "ok"}


def test_update_job_to_failed_with_error(conn):
    job = Job()
    insert_job(conn, job)
    updated = update_job_status(conn, job.id, JobStatus.FAILED, error="timeout")
    assert updated.status == JobStatus.FAILED
    assert updated.error == "timeout"


def test_claim_pending_jobs(conn):
    j1 = Job(queue="q1")
    j2 = Job(queue="q1")
    j3 = Job(queue="q2")
    insert_job(conn, j1)
    insert_job(conn, j2)
    insert_job(conn, j3)

    claimed = claim_pending_jobs(conn, queue="q1", limit=5)
    assert len(claimed) == 2
    for j in claimed:
        assert j.status == JobStatus.RUNNING
        assert j.started_at is not None
        assert j.attempts >= 1


def test_claim_respects_limit(conn):
    for _ in range(5):
        insert_job(conn, Job(queue="q"))
    claimed = claim_pending_jobs(conn, queue="q", limit=2)
    assert len(claimed) == 2


def test_claim_respects_run_at_delay(conn):
    future = datetime(2099, 1, 1, tzinfo=timezone.utc)
    j = Job(queue="q", run_at=future)
    insert_job(conn, j)
    claimed = claim_pending_jobs(conn, queue="q")
    assert len(claimed) == 0


def test_list_jobs_all(conn):
    for i in range(5):
        insert_job(conn, Job(queue="q", payload={"i": i}))
    jobs, total = list_jobs(conn)
    assert total == 5
    assert len(jobs) == 5


def test_list_jobs_filter_status(conn):
    insert_job(conn, Job())
    j2 = Job()
    insert_job(conn, j2)
    update_job_status(conn, j2.id, JobStatus.COMPLETED)

    pending, t1 = list_jobs(conn, status=JobStatus.PENDING)
    completed, t2 = list_jobs(conn, status=JobStatus.COMPLETED)
    assert t1 == 1
    assert t2 == 1


def test_list_jobs_filter_queue(conn):
    insert_job(conn, Job(queue="a"))
    insert_job(conn, Job(queue="b"))
    jobs, total = list_jobs(conn, queue="a")
    assert total == 1


def test_get_queue_stats(conn):
    insert_job(conn, Job(queue="q1"))
    insert_job(conn, Job(queue="q1"))
    j = Job(queue="q1")
    insert_job(conn, j)
    update_job_status(conn, j.id, JobStatus.COMPLETED)

    stats = get_queue_stats(conn)
    assert "q1" in stats
    assert stats["q1"]["pending"] == 2
    assert stats["q1"]["completed"] == 1
    assert stats["q1"]["total"] == 3


def test_purge_completed(conn):
    j1 = Job()
    j2 = Job()
    insert_job(conn, j1)
    insert_job(conn, j2)
    update_job_status(conn, j2.id, JobStatus.COMPLETED)

    deleted = purge_completed(conn)
    assert deleted == 1
    remaining, _ = list_jobs(conn)
    assert len(remaining) == 1


def test_retry_dead_letters(conn):
    j = Job()
    insert_job(conn, j)
    update_job_status(conn, j.id, JobStatus.DEAD, error="exhausted")

    retried = retry_dead_letters(conn)
    assert retried == 1
    fetched = get_job(conn, j.id)
    assert fetched.status == JobStatus.PENDING
    assert fetched.attempts == 0


def test_delete_job(conn):
    j = Job()
    insert_job(conn, j)
    assert delete_job(conn, j.id) is True
    assert get_job(conn, j.id) is None


def test_delete_nonexistent(conn):
    assert delete_job(conn, "nope") is False
