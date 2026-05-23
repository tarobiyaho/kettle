"""Tests for the FastAPI REST API."""
import json


def test_health(api_client):
    r = api_client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_enqueue_endpoint(api_client):
    r = api_client.post("/api/enqueue", json={"queue": "test", "payload": {"x": 1}})
    assert r.status_code == 200
    data = r.json()
    assert data["queue"] == "test"
    assert data["payload"] == {"x": 1}
    assert data["status"] == "pending"


def test_list_jobs_empty(api_client):
    r = api_client.get("/api/jobs")
    assert r.status_code == 200
    data = r.json()
    assert data["total"] == 0


def test_list_jobs_with_data(api_client):
    api_client.post("/api/enqueue", json={"payload": {"a": 1}})
    api_client.post("/api/enqueue", json={"payload": {"a": 2}})
    r = api_client.get("/api/jobs")
    assert r.json()["total"] == 2


def test_get_job(api_client):
    resp = api_client.post("/api/enqueue", json={"payload": {"k": "v"}})
    job_id = resp.json()["id"]

    r = api_client.get(f"/api/jobs/{job_id}")
    assert r.status_code == 200
    assert r.json()["id"] == job_id


def test_get_job_not_found(api_client):
    r = api_client.get("/api/jobs/nonexistent")
    assert r.status_code == 404


def test_delete_job(api_client):
    resp = api_client.post("/api/enqueue", json={})
    job_id = resp.json()["id"]

    r = api_client.delete(f"/api/jobs/{job_id}")
    assert r.status_code == 200
    assert r.json()["deleted"] is True


def test_delete_not_found(api_client):
    r = api_client.delete("/api/jobs/nope")
    assert r.status_code == 404


def test_stats_endpoint(api_client):
    api_client.post("/api/enqueue", json={"queue": "q1"})
    r = api_client.get("/api/stats")
    assert r.status_code == 200
    data = r.json()
    assert len(data["queues"]) >= 1
    assert data["totals"]["total"] >= 1


def test_enqueue_with_priority_and_delay(api_client):
    r = api_client.post("/api/enqueue", json={"payload": {}, "priority": 10, "delay_seconds": 30})
    assert r.status_code == 200
    data = r.json()
    assert data["priority"] == 10


def test_purge_endpoint(api_client, conn):
    """Test purge of completed jobs using the shared conn fixture."""
    from kettle.models import Job, JobStatus
    from kettle.db import insert_job, update_job_status

    j = Job()
    insert_job(conn, j)
    update_job_status(conn, j.id, JobStatus.COMPLETED)

    r = api_client.post("/api/purge")
    assert r.status_code == 200
    assert r.json()["retried"] == 1


def test_retry_dead_endpoint(api_client, conn):
    """Test retry of dead-letter jobs using the shared conn fixture."""
    from kettle.models import Job, JobStatus
    from kettle.db import insert_job, update_job_status

    j = Job(max_retries=0)
    insert_job(conn, j)
    update_job_status(conn, j.id, JobStatus.DEAD, error="exhausted")

    r = api_client.post("/api/retry-dead")
    assert r.status_code == 200
    assert r.json()["retried"] == 1
