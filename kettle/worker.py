"""Worker pool for Kettle — processes jobs from the queue."""
from __future__ import annotations

import asyncio
import signal
import sqlite3
import time
from datetime import datetime, timezone
from typing import Any, Callable, Optional

from kettle.db import get_connection, DEFAULT_DB
from kettle.models import Job, JobStatus
from kettle.queue import dequeue, nack


class WorkerPool:
    """Concurrent job worker pool."""

    def __init__(
        self,
        handler: Callable[[dict[str, Any]], Any],
        queue: str = "default",
        concurrency: int = 4,
        poll_interval: float = 1.0,
        db_path: str = DEFAULT_DB,
        backoff_base: float = 2.0,
    ):
        self.handler = handler
        self.queue = queue
        self.concurrency = concurrency
        self.poll_interval = poll_interval
        self.db_path = db_path
        self.backoff_base = backoff_base
        self._running = False
        self._processed = 0
        self._errors = 0

    def _get_conn(self) -> sqlite3.Connection:
        return get_connection(self.db_path)

    def _process_one(self, job: Job) -> None:
        """Process a single job synchronously."""
        conn = self._get_conn()
        try:
            result = self.handler(job.payload)
            from kettle.queue import ack
            ack(conn, job.id, result=result if isinstance(result, dict) else {"output": result})
            self._processed += 1
        except Exception as exc:
            nack(conn, job.id, error=str(exc), requeue=True, backoff_base=self.backoff_base)
            self._errors += 1
        finally:
            conn.close()

    def run_once(self) -> list[Job]:
        """Claim and process a batch of jobs. Returns processed jobs."""
        conn = self._get_conn()
        try:
            jobs = dequeue(conn, queue=self.queue, limit=self.concurrency)
        finally:
            conn.close()

        for job in jobs:
            self._process_one(job)

        return jobs

    def run_loop(self) -> None:
        """Run the worker loop until stopped."""
        self._running = True

        def _handle_signal(signum, frame):
            self._running = False

        signal.signal(signal.SIGINT, _handle_signal)
        signal.signal(signal.SIGTERM, _handle_signal)

        while self._running:
            jobs = self.run_once()
            if not jobs:
                time.sleep(self.poll_interval)

    def stop(self) -> None:
        """Signal the worker to stop."""
        self._running = False

    @property
    def stats(self) -> dict[str, int]:
        return {"processed": self._processed, "errors": self._errors}
