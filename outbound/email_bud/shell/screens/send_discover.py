"""SendDiscoverScreen — step 1 of the send flow: show due leads by step."""

from __future__ import annotations

from typing import TYPE_CHECKING

from rich.console import Console

from email_bud.commands.send_flow import get_due_leads
from email_bud.shared.base import is_dry_run
from email_bud.shared.cache import DataCache
from email_bud.shared.formatter import make_sequence_progress
from email_bud.shell.screens.send_state import SendFlowState

if TYPE_CHECKING:
    from email_bud.shell.screens.send_preview import SendPreviewScreen


class SendDiscoverScreen:
    """Step 1 of the send flow — show due leads count by step.

    Keys:
        enter  Proceed to SendPreviewScreen with the due leads list
        q      Pop screen (back to launcher)
        R      Refresh cache and re-render
    """

    __slots__ = ("_cache", "_state", "_flash")

    def __init__(self, cache: DataCache, state: SendFlowState) -> None:
        self._cache = cache
        self._state = state
        self._flash: str | None = None

    # ─── render ──────────────────────────────────────────────────────────────

    def render(self, console: Console) -> None:
        if self._flash:
            console.print(f"[yellow]{self._flash}[/yellow]")
            self._flash = None

        leads = self._cache.leads
        due_leads = get_due_leads(leads, max_results=self._state.max_leads)

        # Update state with current due leads (ensures preview/execute have fresh data)
        self._state.leads = due_leads

        if not due_leads:
            console.print("\n[bold yellow]No leads due for email today.[/bold yellow]")
            console.print(
                "\n[dim]Leads are due when their step delay has elapsed and they "
                "haven't been stopped.[/dim]"
            )
        else:
            # Count by step
            by_step: dict[int, int] = {s: 0 for s in range(1, 6)}
            for lead in due_leads:
                s = lead.get("next_step", 1)
                by_step[s] = by_step.get(s, 0) + 1

            console.print(f"\n[bold]Found [green]{len(due_leads)}[/green] leads due for email.[/bold]")
            console.print(make_sequence_progress(by_step))

        console.print(
            f"\n[dim]DRY_RUN: [yellow]{'ON' if is_dry_run() else 'OFF'}[/yellow]"
            f"   ·   ↵ proceed to preview  ·  q cancel[/dim]"
        )

    # ─── key handling ────────────────────────────────────────────────────────

    def handle_key(self, key: str) -> "SendPreviewScreen | None | str":
        if key == "q":
            return "pop"
        if key == "enter":
            return self._proceed()
        if key == "r":
            self._cache.refresh()
            return None
        return None

    def _proceed(self) -> "SendPreviewScreen | None":
        if not self._state.leads:
            self._flash = "[red]No leads due — cannot proceed.[/red]"
            return None
        from email_bud.shell.screens.send_preview import SendPreviewScreen
        return SendPreviewScreen(self._cache, self._state)
