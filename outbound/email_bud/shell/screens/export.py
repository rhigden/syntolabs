"""ExportScreen — runs CSV export as a background job with live output streaming."""

from __future__ import annotations

from rich.console import Console

from email_bud.shared.cache import DataCache
from email_bud.shared.jobs.export_job import ExportJob


class ExportScreen:
    """Runs CSV export as a background job with live output streaming.

    Keys:
        q       Pop and return to launcher
        R       Refresh cache
    """

    __slots__ = ("_cache", "_job", "_started", "_output_path")

    def __init__(self, cache: DataCache, output_path: str = "data/leads-exported.csv") -> None:
        self._cache = cache
        self._output_path = output_path
        self._job: ExportJob | None = None
        self._started = False

    # ─── render ──────────────────────────────────────────────────────────────

    def render(self, console: Console) -> None:
        if not self._started:
            self._job = ExportJob(output_path=self._output_path)
            self._job.start()
            self._started = True

        if self._job is not None:
            for line in self._job.read_pending_output():
                console.print(line)

            if self._job.is_done():
                console.print("\n[dim]q — return to launcher[/dim]")
            else:
                console.print("\n[dim]Exporting... (q to cancel)[/dim]")

    # ─── key handling ────────────────────────────────────────────────────────

    def handle_key(self, key: str) -> "None | str":
        if key == "q":
            return "pop"

        if key == "r":
            self._cache.refresh()
            return None

        return None
