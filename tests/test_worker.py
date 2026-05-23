"""Tests for the worker pool."""
from kettle.db import get_job, init_db
from kettle.models import EnqueueRequest, JobStatus
from kettle.queue import enqueue
from kettle.worker import WorkerPool


def test_worker_run_once_processes_jobs(db_path):
    conn = init_db(db_path)
    enqueue(conn, EnqueueRequest(payload={"task": "a"}))
    enqueue(conn, EnqueueRequest(payload={"task": "b"}))
    conn.close()

    results = []
    def handler(payload):
        results.append(payload["task"])
        return {"done": True}

    pool = WorkerPool(handler, db_path=db_path, concurrency=4)
    processed = pool.run_once()

    assert len(processed) == 2
    assert sorted(results) == ["a", "b"]
    assert pool.stats["processed"] == 2
    assert pool.stats["errors"] == 0


def test_worker_run_once_handles_errors(db_path):
    conn = init_db(db_path)
    enqueue(conn, EnqueueRequest(payload={"bad": True}, max_retries=1))
    conn.close()

    def handler(payload):
        raise RuntimeError("fail!")

    pool = WorkerPool(handler, db_path=db_path)
    processed = pool.run_once()

    assert len(processed) == 1
    assert pool.stats["errors"] == 1


def test_worker_run_once_empty_queue(db_path):
    init_db(db_path)

    def handler(payload):
        pass

    pool = WorkerPool(handler, db_path=db_path)
    processed = pool.run_once()
    assert processed == []
    assert pool.stats["processed"] == 0


def test_worker_stop(db_path):
    init_db(db_path)
    pool = WorkerPool(lambda p: None, db_path=db_path)
    pool._running = True
    pool.stop()
    assert pool._running is False
