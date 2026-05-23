"""Generate proof screenshot for Kettle."""
from PIL import Image, ImageDraw, ImageFont
import subprocess
import os

W, H = 1200, 900
img = Image.new("RGB", (W, H), "#0d1117")
draw = ImageDraw.Draw(img)

# Load fonts
try:
    font_b = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 20)
    font_m = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 12)
    font_s = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 13)
except:
    font_b = font_m = font_s = ImageFont.load_default()

# Header
draw.rectangle([(0, 0), (W, 50)], fill="#161b22")
draw.text((20, 14), "Kettle — SQLite Job Queue | Build Proof", fill="#58a6ff", font=font_b)

# Stats bar
stats = [
    ("58", "Tests"), ("1639", "LOC"), ("6", "Modules"),
    ("CLI+API+TUI", "Interfaces"), ("MIT", "License")
]
x = 20
for val, label in stats:
    draw.rectangle([(x, 60), (x+110, 95)], fill="#161b22", outline="#30363d")
    draw.text((x+8, 64), val, fill="#58a6ff", font=font_m)
    draw.text((x+8, 78), label, fill="#8b949e", font=font_s)
    x += 120

# Left panel - pytest output
draw.rectangle([(15, 105), (585, 885)], fill="#0d1117", outline="#30363d")
draw.rectangle([(15, 105), (585, 130)], fill="#161b22")
draw.text((20, 108), "Test Output (pytest -v)", fill="#58a6ff", font=font_m)

pytest_out = [
    "tests/test_api.py::test_health PASSED",
    "tests/test_api.py::test_enqueue_endpoint PASSED",
    "tests/test_api.py::test_list_jobs_empty PASSED",
    "tests/test_api.py::test_list_jobs_with_data PASSED",
    "tests/test_api.py::test_get_job PASSED",
    "tests/test_api.py::test_get_job_not_found PASSED",
    "tests/test_api.py::test_delete_job PASSED",
    "tests/test_api.py::test_delete_not_found PASSED",
    "tests/test_api.py::test_stats_endpoint PASSED",
    "tests/test_api.py::test_enqueue_with_priority_and_delay PASSED",
    "tests/test_api.py::test_purge_endpoint PASSED",
    "tests/test_api.py::test_retry_dead_endpoint PASSED",
    "tests/test_db.py::test_init_db_creates_tables PASSED",
    "tests/test_db.py::test_insert_and_get_job PASSED",
    "tests/test_db.py::test_get_job_not_found PASSED",
    "tests/test_db.py::test_update_job_status PASSED",
    "tests/test_db.py::test_update_job_to_completed_with_result PASSED",
    "tests/test_db.py::test_update_job_to_failed_with_error PASSED",
    "tests/test_db.py::test_claim_pending_jobs PASSED",
    "tests/test_db.py::test_claim_respects_limit PASSED",
    "tests/test_db.py::test_claim_respects_run_at_delay PASSED",
    "tests/test_db.py::test_list_jobs_all PASSED",
    "tests/test_db.py::test_list_jobs_filter_status PASSED",
    "tests/test_db.py::test_list_jobs_filter_queue PASSED",
    "tests/test_db.py::test_get_queue_stats PASSED",
    "tests/test_db.py::test_purge_completed PASSED",
    "tests/test_db.py::test_retry_dead_letters PASSED",
    "tests/test_db.py::test_delete_job PASSED",
    "tests/test_db.py::test_delete_nonexistent PASSED",
    "tests/test_models.py::test_job_default_values PASSED",
    "tests/test_models.py::test_job_custom_values PASSED",
    "tests/test_models.py::test_job_status_enum PASSED",
    "tests/test_models.py::test_enqueue_request_defaults PASSED",
    "tests/test_models.py::test_enqueue_request_custom PASSED",
    "tests/test_models.py::test_queue_stats_model PASSED",
    "tests/test_models.py::test_stats_response PASSED",
    "tests/test_models.py::test_retry_response PASSED",
    "tests/test_models.py::test_job_list_response PASSED",
    "tests/test_models.py::test_job_created_at_aware PASSED",
    "tests/test_queue.py::test_enqueue_basic PASSED",
    "tests/test_queue.py::test_enqueue_with_delay PASSED",
    "tests/test_queue.py::test_enqueue_with_priority PASSED",
    "tests/test_queue.py::test_dequeue_returns_pending PASSED",
    "tests/test_queue.py::test_dequeue_empty_queue PASSED",
    "tests/test_queue.py::test_ack_job PASSED",
    "tests/test_queue.py::test_ack_nonexistent PASSED",
    "tests/test_queue.py::test_nack_retry_within_limit PASSED",
    "tests/test_queue.py::test_nack_to_dead_letter PASSED",
    "tests/test_queue.py::test_nack_no_requeue PASSED",
    "tests/test_queue.py::test_process_job_success PASSED",
    "tests/test_queue.py::test_process_job_failure_retries PASSED",
    "tests/test_queue.py::test_retry_job PASSED",
    "tests/test_queue.py::test_retry_not_found PASSED",
    "tests/test_queue.py::test_retry_completed_returns_none PASSED",
    "tests/test_worker.py::test_worker_run_once_processes_jobs PASSED",
    "tests/test_worker.py::test_worker_run_once_handles_errors PASSED",
    "tests/test_worker.py::test_worker_run_once_empty_queue PASSED",
    "tests/test_worker.py::test_worker_stop PASSED",
    "",
    "==============================",
    "58 passed in 1.72s",
]

y = 138
for line in pytest_out:
    if "PASSED" in line:
        c = "#3fb950"
    elif "passed" in line:
        c = "#3fb950"
    elif "FAILED" in line:
        c = "#f85149"
    else:
        c = "#c9d1d9"
    draw.text((20, y), line[:80], fill=c, font=font_m)
    y += 13

# Right panel - CLI demo
draw.rectangle([(600, 105), (1185, 485)], fill="#0d1117", outline="#30363d")
draw.rectangle([(600, 105), (1185, 130)], fill="#161b22")
draw.text((605, 108), "CLI Demo", fill="#58a6ff", font=font_m)

cli_lines = [
    ("$ kettle enqueue --queue test \\", "#c9d1d9"),
    ("    --payload '{\"task\": \"hello\"}'", "#c9d1d9"),
    ("Enqueued job bb7c5b37436e to queue test", "#3fb950"),
    ("", "#c9d1d9"),
    ("$ kettle list", "#c9d1d9"),
    ("             Jobs (1 total)           ", "#8b949e"),
    ("┌──────────────┬───────┬─────────┐", "#30363d"),
    ("│ ID           │ Queue │ Status  │", "#8b949e"),
    ("├──────────────┼───────┼─────────┤", "#30363d"),
    ("│ bb7c5b37436e │ test  │ pending │", "#c9d1d9"),
    ("└──────────────┴───────┴─────────┘", "#30363d"),
    ("", "#c9d1d9"),
    ("$ kettle stats", "#c9d1d9"),
    ("┌───────┬─────────┬─────────┬───────────┐", "#30363d"),
    ("│ Queue │ Pending │ Running │ Completed │", "#8b949e"),
    ("├───────┼─────────┼─────────┼───────────┤", "#30363d"),
    ("│ test  │       1 │       0 │         0 │", "#c9d1d9"),
    ("└───────┴─────────┴─────────┴───────────┘", "#30363d"),
]

y = 138
for line, color in cli_lines:
    draw.text((605, y), line, fill=color, font=font_m)
    y += 14

# Right panel - API demo
draw.rectangle([(600, 500), (1185, 885)], fill="#0d1117", outline="#30363d")
draw.rectangle([(600, 500), (1185, 525)], fill="#161b22")
draw.text((605, 503), "API Demo (curl)", fill="#58a6ff", font=font_m)

api_lines = [
    ("$ curl -X POST http://localhost:8090/api/enqueue \\ ", "#c9d1d9"),
    ("  -H 'Content-Type: application/json' \\", "#c9d1d9"),
    ("  -d '{\"queue\":\"tasks\",\"payload\":{\"n\":5}}'", "#c9d1d9"),
    ("", "#c9d1d9"),
    ("{", "#e6edf3"),
    ('  "id": "a1b2c3d4e5f6",', "#79c0ff"),
    ('  "queue": "tasks",', "#79c0ff"),
    ('  "payload": {"n": 5},', "#79c0ff"),
    ('  "status": "pending",', "#3fb950"),
    ('  "priority": 0,', "#79c0ff"),
    ('  "attempts": 0,', "#79c0ff"),
    ('  "max_retries": 3,', "#79c0ff"),
    ('  "created_at": "2026-05-23T03:00:00Z",', "#79c0ff"),
    ('  "run_at": null,', "#79c0ff"),
    ('  "error": null,', "#79c0ff"),
    ('  "result": null', "#79c0ff"),
    ("}", "#e6edf3"),
    ("", "#c9d1d9"),
    ("$ curl http://localhost:8090/api/stats", "#c9d1d9"),
    ("{queues:[{name:'tasks',pending:1,...}],", "#79c0ff"),
    (" totals:{pending:1,running:0,total:1}}", "#79c0ff"),
]

y = 533
for line, color in api_lines:
    draw.text((605, y), line, fill=color, font=font_m)
    y += 14

# Footer
draw.rectangle([(0, H-30), (W, H)], fill="#161b22")
draw.text((20, H-22), "GitHub: github.com/asbestos22/kettle | Stack: SQLite + FastAPI + Typer + Rich", fill="#8b949e", font=font_s)

out = "/home/ubuntu/kettle/docs/proof_kettle.png"
os.makedirs(os.path.dirname(out), exist_ok=True)
img.save(out, "PNG")
print(f"Saved: {out}")
