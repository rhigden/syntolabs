"""SendPreviewScreen — step 2 of the send flow: enrichment quality checklist."""

from __future__ import annotations

from typing import TYPE_CHECKING

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from email_bud.shared.cache import DataCache
from email_bud.shell.screens.send_state import SendFlowState

if TYPE_CHECKING:
    from email_bud.shell.screens.send_execute import SendExecuteScreen


class SendPreviewScreen:
    """Step 2 of the send flow — show enrichment quality checklist before sending.

    Shows first 5 leads with their enrichment quality indicators (has website,
    has team size, has personalization data).  Enter proceeds to
    SendExecuteScreen.  q cancels and pops.

    Keys:
        enter  Proceed to SendExecuteScreen
        q      Pop screen (back to launcher)
        R      Refresh cache
    """

    __slots__ = ("_cache", "_state")

    def __init__(self, cache: DataCache, state: SendFlowState) -> None:
        self._cache = cache
        self._state = state

    # ─── render ──────────────────────────────────────────────────────────────

    def render(self, console: Console) -> None:
        due_leads = self._state.leads

        console.print(f"\n[bold]PREVIEW (first 5 of {len(due_leads)})[/bold]")

        table = Table.grid(padding=(0, 1))
        table.add_column("#", justify="right")
        table.add_column("Name")
        table.add_column("Company")
        table.add_column("Step")
        table.add_column("Website", justify="center")
        table.add_column("Team", justify="center")
        table.add_column("Subject")
        table.add_column(style="dim")

        for i, lead in enumerate(due_leads[:5]):
            step = lead.get("next_step", 1)
            # Enrichment quality indicators
            has_website = bool(lead.get("enriched_website"))
            has_team = bool(lead.get("enriched_team_size"))
            # Personalization data check
            personalizable = bool(
                lead.get("enriched_description") or
                lead.get("enriched_services") or
                lead.get("enriched_is_agency")
            )

            web_ok = "[green]✓[/green]" if has_website else "[red]✗[/red]"
            team_ok = "[green]✓[/green]" if has_team else "[dim]—[/dim]"
            personal_ok = "[green]✓[/green]" if personalizable else "[dim]—[/dim]"

            name = lead.get("name", "?")
            company = lead.get("company", "?")
            subject = "—"  # preview only shows subject; full build_email done at send

            table.add_row(
                str(i + 1),
                name,
                company,
                str(step),
                web_ok,
                team_ok,
                personal_ok,
                f"[dim]Subject: {subject}[/dim]",
            )

        console.print(table)
        console.print(
            f"\n[dim]↵ send to all {len(due_leads)} leads  ·  "
            f"q cancel  ·  R refresh[/dim]"
        )

    # ─── key handling ────────────────────────────────────────────────────────

    def handle_key(self, key: str) -> "SendExecuteScreen | None | str":
        if key == "q":
            return "pop"
        if key == "enter":
            return self._proceed()
        if key == "r":
            self._cache.refresh()
            return None
        return None

    def _proceed(self) -> "SendExecuteScreen":
        from email_bud.shell.screens.send_execute import SendExecuteScreen
        return SendExecuteScreen(self._cache, self._state)
