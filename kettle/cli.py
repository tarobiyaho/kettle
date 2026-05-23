"""Typer CLI for Kettle job queue."""
from __future__ import annotations

import json
import sys
from typing import Optional

import typer
from rich.console import Console
from rich.table import Table

app = typer.Typer(
    name="kettle",
    help="Lightweight job queue with at-least-once delivery, retries, and a TUI monitor.",
    add_completion=False,
)
console = Console()

DB_PATH: Optional[str] = None


def _get_db_path() -> str:
    global DB_PATH
    if DB_PATH:
        return DB_PATH
    from kettle.db import DEFAULT_DB
    return DEFAULT_DB


def _get_conn():
    from kettle.db import get_connection, init_db
    path = _get_db_path()
    init_db(path)
    return get_connection(path)


@app.command()
def enqueue(
    queue: str = typer.Option("default", "--queue", "-q", help="Queue name"),
    payload: str = typer.Option("{}", "--payload", "-p", help="JSON payload"),
    priority: int = typer.Option(0, "--priority", help="Job priority (higher = sooner)"),
    max_retries: int = typer.Option(3, "--max-retries", help="Max retry attempts"),
    delay: float = typer.Option(0, "--delay", "-d", help="Delay in seconds before job is available"),
):
    """Enqueue a new job."""
    from kettle.models import EnqueueRequest
    from kettle.queue import enqueue as _enqueue

    try:
        data = json.loads(payload)
    except json.JSONDecodeError:
        console.print("[red]Invalid JSON payload[/red]")
        raise typer.Exit(1)

    conn = _get_conn()
    try:
        req = EnqueueRequest(queue=queue, payload=data, priority=priority, max_retries=max_retries, delay_seconds=delay)
        job = _enqueue(conn, req)
        console.print(f"[green]Enqueued[/green] job [cyan]{job.id}[/cyan] to queue [cyan]{queue}[/cyan]")
    finally:
        conn.close()


@app.command("list")
def list_cmd(
    queue: Optional[str] = typer.Option(None, "--queue", "-q", help="Filter by queue"),
    status: Optional[str] = typer.Option(None, "--status", "-s", help="Filter by status"),
    limit: int = typer.Option(20, "--limit", "-n", help="Max results"),
):
    """List jobs in the queue."""
    from kettle.db import list_jobs
    from kettle.models import JobStatus

    conn = _get_conn()
    try:
        st = JobStatus(status) if status else None
        jobs, total = list_jobs(conn, queue=queue, status=st, limit=limit)
    finally:
        conn.close()

    table = Table(title=f"Jobs ({total} total)")
    table.add_column("ID", style="dim")
    table.add_column("Queue", style="cyan")
    table.add_column("Status")
    table.add_column("Priority", justify="right")
    table.add_column("Attempts")
    table.add_column("Error", max_width=40)

    status_styles = {"pending": "yellow", "running": "blue", "completed": "green", "failed": "red", "dead": "red dim"}

    for job in jobs:
        s = job.status.value if hasattr(job.status, "value") else job.status
        style = status_styles.get(s, "white")
        table.add_row(
            job.id,
            job.queue,
            f"[{style}]{s}[/{style}]",
            str(job.priority),
            f"{job.attempts}/{job.max_retries}",
            (job.error or "")[:40],
        )

    console.print(table)


@app.command()
def stats():
    """Show queue statistics."""
    from kettle.db import get_queue_stats

    conn = _get_conn()
    try:
        raw = get_queue_stats(conn)
    finally:
        conn.close()

    table = Table(title="Queue Stats")
    table.add_column("Queue", style="cyan bold")
    table.add_column("Pending", justify="right", style="yellow")
    table.add_column("Running", justify="right", style="blue")
    table.add_column("Completed", justify="right", style="green")
    table.add_column("Failed", justify="right", style="red")
    table.add_column("Dead", justify="right", style="red dim")
    table.add_column("Total", justify="right", style="bold")

    for name, s in sorted(raw.items()):
        table.add_row(name, str(s["pending"]), str(s["running"]), str(s["completed"]), str(s["failed"]), str(s["dead"]), str(s["total"]))

    console.print(table)


@app.command()
def retry(
    job_id: Optional[str] = typer.Argument(None, help="Job ID to retry"),
    dead: bool = typer.Option(False, "--dead", help="Retry all dead-letter jobs"),
    queue: Optional[str] = typer.Option(None, "--queue", "-q", help="Filter by queue (with --dead)"),
):
    """Retry a specific job or all dead-letter jobs."""
    from kettle.db import retry_dead_letters
    from kettle.queue import retry_job

    conn = _get_conn()
    try:
        if dead:
            count = retry_dead_letters(conn, queue)
            console.print(f"[green]Retried {count} dead-letter jobs[/green]")
        elif job_id:
            result = retry_job(conn, job_id)
            if result:
                console.print(f"[green]Retried job {job_id}[/green]")
            else:
                console.print(f"[red]Job {job_id} not found or not retryable[/red]")
                raise typer.Exit(1)
        else:
            console.print("[red]Provide a job ID or use --dead[/red]")
            raise typer.Exit(1)
    finally:
        conn.close()


@app.command()
def purge(
    queue: Optional[str] = typer.Option(None, "--queue", "-q", help="Filter by queue"),
):
    """Purge completed jobs."""
    from kettle.db import purge_completed

    conn = _get_conn()
    try:
        count = purge_completed(conn, queue)
        console.print(f"[green]Purged {count} completed jobs[/green]")
    finally:
        conn.close()


@app.command()
def monitor(
    refresh: float = typer.Option(2.0, "--refresh", "-r", help="Refresh rate in seconds"),
):
    """Launch the TUI monitor."""
    from kettle.tui import run_tui
    run_tui(_get_db_path(), refresh_rate=refresh)


@app.command()
def serve(
    host: str = typer.Option("0.0.0.0", help="Bind host"),
    port: int = typer.Option(8090, help="Bind port"),
):
    """Start the REST API server."""
    import uvicorn
    from kettle.db import init_db
    init_db(_get_db_path())
    uvicorn.run("kettle.api:app", host=host, port=port, log_level="info")


def main():
    app()


if __name__ == "__main__":
    main()
