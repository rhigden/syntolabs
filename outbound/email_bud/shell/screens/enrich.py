"""EnrichScreen — runs lead enrichment as a background job with live output streaming."""

from __future__ import annotations

from rich.console import Console

from email_bud.shared.cache import DataCache
from email_bud.shared.jobs import EnrichJob


class EnrichScreen:
    """Run lead enrichment as a background job with live output streaming.

    On first render: starts EnrichJob as a daemon thread.
    Each render: drains pending output from the job queue and displays it.
    When the job finishes: shows completion summary.

    Keys:
        q       Pop and return to launcher
        R       Refresh cache
    """

    __slots__ = ("_cache", "_job", "_started", "_cancelled", "_max_leads")

    def __init__(self, cache: DataCache, max_leads: int = 20) -> None:
        self._cache = cache
        self._max_leads = max_leads
        self._job: EnrichJob | None = None
        self._started = False
        self._cancelled = False

    # ─── render ──────────────────────────────────────────────────────────────

    def render(self, console: Console) -> None:
        if self._cancelled:
            console.print("\n[yellow]Enrichment cancelled.[/yellow]\n")
            console.print("\n[dim]q — return to launcher[/dim]")
            return

        if not self._started:
            self._job = EnrichJob(max_leads=self._max_leads)
            self._job.start()
            self._started = True

        if self._job is not None:
            for line in self._job.read_pending_output():
                console.print(line)

            if self._job.is_done():
                console.print("\n[bold green]Enrichment complete.[/bold green]")
                console.print("\n[dim]q — return to launcher[/dim]")
            else:
                console.print("\n[dim]Enriching... (q to cancel)[/dim]")

    # ─── key handling ────────────────────────────────────────────────────────

    def handle_key(self, key: str) -> "None | str":
        if key == "q":
            return "pop"

        if key == "r":
            self._cache.refresh()
            return None

        return None
