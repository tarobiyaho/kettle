"""Rich TUI monitor for Kettle queue."""
from __future__ import annotations

import sqlite3
import time
from datetime import datetime, timezone
from typing import Optional

from rich.console import Console
from rich.layout import Layout
from rich.live import Live
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from kettle.db import get_connection, get_queue_stats, list_jobs, DEFAULT_DB
from kettle.models import JobStatus


def _make_stats_table(stats: dict[str, dict[str, int]]) -> Table:
    """Build a table showing per-queue stats."""
    table = Table(title="Queue Stats", expand=True, show_lines=True)
    table.add_column("Queue", style="cyan bold")
    table.add_column("Pending", justify="right", style="yellow")
    table.add_column("Running", justify="right", style="blue")
    table.add_column("Completed", justify="right", style="green")
    table.add_column("Failed", justify="right", style="red")
    table.add_column("Dead", justify="right", style="red dim")
    table.add_column("Total", justify="right", style="white bold")

    for name, s in sorted(stats.items()):
        table.add_row(
            name,
            str(s["pending"]),
            str(s["running"]),
            str(s["completed"]),
            str(s["failed"]),
            str(s["dead"]),
            str(s["total"]),
        )

    if not stats:
        table.add_row("[dim]no data[/dim]", "-", "-", "-", "-", "-", "-")

    return table


def _make_jobs_table(jobs: list, title: str = "Recent Jobs") -> Table:
    """Build a table of jobs."""
    table = Table(title=title, expand=True, show_lines=False)
    table.add_column("ID", style="dim", max_width=14)
    table.add_column("Queue", style="cyan")
    table.add_column("Status", max_width=10)
    table.add_column("Priority", justify="right")
    table.add_column("Attempts", justify="right")
    table.add_column("Error", max_width=40, style="red")

    status_styles = {
        "pending": "yellow",
        "running": "blue",
        "completed": "green",
        "failed": "red",
        "dead": "red dim",
    }

    for job in jobs[:20]:
        style = status_styles.get(job.status.value if hasattr(job.status, 'value') else job.status, "white")
        table.add_row(
            job.id,
            job.queue,
            f"[{style}]{job.status.value if hasattr(job.status, 'value') else job.status}[/{style}]",
            str(job.priority),
            f"{job.attempts}/{job.max_retries}",
            (job.error or "")[:40],
        )

    if not jobs:
        table.add_row("[dim]no jobs[/dim]", "-", "-", "-", "-", "-")

    return table


def run_tui(db_path: str = DEFAULT_DB, refresh_rate: float = 2.0) -> None:
    """Run the interactive TUI monitor."""
    console = Console()

    with Live(
        _build_layout(db_path),
        console=console,
        refresh_per_second=int(1 / refresh_rate),
        screen=True,
    ) as live:
        try:
            while True:
                live.update(_build_layout(db_path))
                time.sleep(refresh_rate)
        except KeyboardInterrupt:
            pass


def _build_layout(db_path: str) -> Layout:
    """Build the full TUI layout."""
    layout = Layout()
    layout.split_column(
        Layout(name="header", size=3),
        Layout(name="body"),
        Layout(name="footer", size=3),
    )

    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    layout["header"].update(
        Panel(
            Text(f"  Kettle Monitor  |  {now}", style="bold cyan"),
            style="blue",
        )
    )

    conn = get_connection(db_path)
    try:
        stats = get_queue_stats(conn)
        jobs, total = list_jobs(conn, limit=50)
    finally:
        conn.close()

    layout["body"].split_row(
        Layout(name="stats", ratio=1),
        Layout(name="jobs", ratio=3),
    )

    layout["stats"].update(_make_stats_table(stats))
    layout["jobs"].update(_make_jobs_table(jobs, f"Recent Jobs ({total} total)"))

    layout["footer"].update(
        Panel(
            Text("  Press Ctrl+C to exit", style="dim"),
            style="dim",
        )
    )

    return layout
