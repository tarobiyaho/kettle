"""Pydantic models for Kettle job queue."""
from __future__ import annotations

import enum
import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from pydantic import BaseModel, Field


class JobStatus(str, enum.Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    DEAD = "dead"


class Job(BaseModel):
    """Represents a single job in the queue."""

    id: str = Field(default_factory=lambda: uuid.uuid4().hex[:12])
    queue: str = "default"
    payload: dict[str, Any] = Field(default_factory=dict)
    status: JobStatus = JobStatus.PENDING
    priority: int = 0
    attempts: int = 0
    max_retries: int = 3
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    run_at: Optional[datetime] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    error: Optional[str] = None
    result: Optional[dict[str, Any]] = None

    model_config = {"protected_namespaces": ()}


class EnqueueRequest(BaseModel):
    """Request body for enqueuing a job."""

    queue: str = "default"
    payload: dict[str, Any] = Field(default_factory=dict)
    priority: int = 0
    max_retries: int = 3
    delay_seconds: float = 0


class JobListResponse(BaseModel):
    """Response for listing jobs."""

    jobs: list[Job]
    total: int
    queue: Optional[str] = None


class QueueStats(BaseModel):
    """Stats for a single queue."""

    name: str
    pending: int = 0
    running: int = 0
    completed: int = 0
    failed: int = 0
    dead: int = 0
    total: int = 0


class StatsResponse(BaseModel):
    """Response for queue stats."""

    queues: list[QueueStats]
    totals: QueueStats


class RetryResponse(BaseModel):
    """Response for retry operations."""

    retried: int
    message: str
