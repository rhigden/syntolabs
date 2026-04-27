"""SendExecuteScreen — step 3 of the send flow: run SendJob and stream results."""

from __future__ import annotations

from rich.console import Console

from email_bud.shared.cache import DataCache
from email_bud.shared.jobs import SendJob
from email_bud.shell.screens.send_state import SendFlowState


class SendExecuteScreen:
    """Step 3 of the send flow — execute the send and stream progress.

    On enter from preview: starts SendJob as a daemon thread.
    Each render: drains pending output from the job queue and displays it.
    When the job finishes: shows completion summary.

    Keys:
        q       Cancel (pop) if job not yet complete; otherwise pop immediately
        enter   Pop and return to launcher after job is complete
        R       Refresh cache (still runs even while job is active)
    """

    __slots__ = ("_cache", "_state", "_job", "_started", "_cancelled")

    def __init__(self, cache: DataCache, state: SendFlowState) -> None:
        self._cache = cache
        self._state = state
        self._job: SendJob | None = None
        self._started = False
        self._cancelled = False

    # ─── render ──────────────────────────────────────────────────────────────

    def render(self, console: Console) -> None:
        if self._cancelled:
            console.print("\n[yellow]Send cancelled.[/yellow]\n")
            console.print("\n[dim]q — return to launcher[/dim]")
            return

        if not self._started:
            self._job = SendJob(dry_run=self._state.dry_run, max_leads=self._state.max_leads)
            self._job.start()
            self._started = True

        if self._job is not None:
            # Drain and display pending output lines
            for line in self._job.read_pending_output():
                console.print(line)

            if self._job.is_done():
                console.print("\n[bold green]Send complete.[/bold green]")
                console.print("\n[dim]q — return to launcher[/dim]")
            else:
                console.print(
                    "\n[dim]Send in progress... (q to cancel)[/dim]"
                )

    # ─── key handling ────────────────────────────────────────────────────────

    def handle_key(self, key: str) -> "None | str":
        if key == "q":
            if self._job is not None and not self._job.is_done():
                self._cancelled = True
            return "pop"

        if key == "enter":
            return None

        if key == "r":
            self._cache.refresh()
            return None

        return None
