"""Tests for high-level queue operations."""
from datetime import datetime, timezone

from kettle.db import get_job, insert_job, update_job_status
from kettle.models import EnqueueRequest, Job, JobStatus
from kettle.queue import ack, dequeue, enqueue, nack, process_job, retry_job


def test_enqueue_basic(conn):
    req = EnqueueRequest(queue="q", payload={"task": "build"})
    job = enqueue(conn, req)
    assert job.status == JobStatus.PENDING
    assert job.queue == "q"
    assert job.payload == {"task": "build"}


def test_enqueue_with_delay(conn):
    req = EnqueueRequest(payload={"x": 1}, delay_seconds=60)
    job = enqueue(conn, req)
    assert job.run_at is not None
    assert job.run_at > job.created_at


def test_enqueue_with_priority(conn):
    req = EnqueueRequest(payload={"x": 1}, priority=10)
    job = enqueue(conn, req)
    assert job.priority == 10


def test_dequeue_returns_pending(conn):
    enqueue(conn, EnqueueRequest(payload={"a": 1}))
    enqueue(conn, EnqueueRequest(payload={"a": 2}))
    jobs = dequeue(conn, queue="default", limit=10)
    assert len(jobs) == 2
    for j in jobs:
        assert j.status == JobStatus.RUNNING


def test_dequeue_empty_queue(conn):
    jobs = dequeue(conn, queue="empty")
    assert jobs == []


def test_ack_job(conn):
    j = enqueue(conn, EnqueueRequest())
    result = ack(conn, j.id, result={"ok": True})
    assert result.status == JobStatus.COMPLETED
    assert result.result == {"ok": True}


def test_ack_nonexistent(conn):
    result = ack(conn, "nope")
    assert result is None


def test_nack_retry_within_limit(conn):
    j = enqueue(conn, EnqueueRequest(max_retries=3))
    # First attempt
    jobs = dequeue(conn)
    assert jobs[0].attempts == 1

    result = nack(conn, j.id, error="temporary fail")
    assert result.status == JobStatus.PENDING  # requeued
    assert result.run_at is not None  # backoff scheduled


def test_nack_to_dead_letter(conn):
    j = enqueue(conn, EnqueueRequest(max_retries=1))
    dequeue(conn)  # attempts becomes 1

    result = nack(conn, j.id, error="permanent fail")
    assert result.status == JobStatus.DEAD


def test_nack_no_requeue(conn):
    j = enqueue(conn, EnqueueRequest())
    dequeue(conn)
    result = nack(conn, j.id, error="skip", requeue=False)
    assert result.status == JobStatus.DEAD


def test_process_job_success(conn):
    j = enqueue(conn, EnqueueRequest(payload={"n": 5}))
    dequeue(conn)

    def handler(payload):
        return {"result": payload["n"] * 2}

    result = process_job(conn, j, handler)
    assert result.status == JobStatus.COMPLETED
    assert result.result == {"result": 10}


def test_process_job_failure_retries(conn):
    j = enqueue(conn, EnqueueRequest(payload={"n": 1}, max_retries=3))
    dequeue(conn)

    def handler(payload):
        raise ValueError("boom")

    result = process_job(conn, j, handler)
    assert result.status == JobStatus.PENDING  # requeued with backoff


def test_retry_job(conn):
    j = enqueue(conn, EnqueueRequest())
    dequeue(conn)
    update_job_status(conn, j.id, JobStatus.DEAD, error="dead")

    retried = retry_job(conn, j.id)
    assert retried.status == JobStatus.PENDING
    assert retried.attempts == 0


def test_retry_not_found(conn):
    assert retry_job(conn, "nope") is None


def test_retry_completed_returns_none(conn):
    j = enqueue(conn, EnqueueRequest())
    ack(conn, j.id)
    assert retry_job(conn, j.id) is None  # only failed/dead
