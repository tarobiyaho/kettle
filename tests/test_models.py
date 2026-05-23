"""Tests for Pydantic models."""
from datetime import datetime, timezone

from kettle.models import (
    EnqueueRequest,
    Job,
    JobListResponse,
    JobStatus,
    QueueStats,
    RetryResponse,
    StatsResponse,
)


def test_job_default_values():
    j = Job()
    assert j.queue == "default"
    assert j.status == JobStatus.PENDING
    assert j.priority == 0
    assert j.attempts == 0
    assert j.max_retries == 3
    assert len(j.id) == 12


def test_job_custom_values():
    j = Job(id="abc123", queue="emails", payload={"to": "a@b.com"}, priority=5, max_retries=5)
    assert j.id == "abc123"
    assert j.queue == "emails"
    assert j.payload == {"to": "a@b.com"}
    assert j.priority == 5
    assert j.max_retries == 5


def test_job_status_enum():
    assert JobStatus.PENDING.value == "pending"
    assert JobStatus.RUNNING.value == "running"
    assert JobStatus.COMPLETED.value == "completed"
    assert JobStatus.FAILED.value == "failed"
    assert JobStatus.DEAD.value == "dead"


def test_enqueue_request_defaults():
    r = EnqueueRequest()
    assert r.queue == "default"
    assert r.payload == {}
    assert r.priority == 0
    assert r.max_retries == 3
    assert r.delay_seconds == 0


def test_enqueue_request_custom():
    r = EnqueueRequest(queue="tasks", payload={"action": "build"}, priority=10, delay_seconds=30)
    assert r.queue == "tasks"
    assert r.priority == 10
    assert r.delay_seconds == 30


def test_queue_stats_model():
    s = QueueStats(name="default", pending=5, running=2, completed=100, failed=3, dead=1, total=111)
    assert s.name == "default"
    assert s.total == 111


def test_stats_response():
    s = StatsResponse(
        queues=[QueueStats(name="q1", total=10)],
        totals=QueueStats(name="ALL", total=10),
    )
    assert len(s.queues) == 1
    assert s.totals.total == 10


def test_retry_response():
    r = RetryResponse(retried=3, message="ok")
    assert r.retried == 3


def test_job_list_response():
    r = JobListResponse(jobs=[], total=0)
    assert r.total == 0


def test_job_created_at_aware():
    now = datetime.now(timezone.utc)
    j = Job(created_at=now)
    assert j.created_at.tzinfo is not None
