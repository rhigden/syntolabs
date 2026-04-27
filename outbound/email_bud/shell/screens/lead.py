"""Lead detail screen — shows full lead info + sequence timeline."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Optional

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from email_bud.data import update_lead
from email_bud.shared.formatter import make_lead_detail_panel
from email_bud.templates import get_subject_variant

if TYPE_CHECKING:
    from email_bud.shared.cache import DataCache


class LeadDetailScreen:
    """Display a single lead's detail panels + sequence timeline.

    Does NOT store the lead dict — reads from cache on every render so
    changes made via 'r' or 's' keys are reflected immediately.
    """

    __slots__ = ("_cache", "_lead_id", "_flash")

    def __init__(self, cache: "DataCache", lead_id: int) -> None:
        self._cache = cache
        self._lead_id = lead_id
        self._flash: str | None = None

    # ─── lead lookup ───────────────────────────────────────────────────────────

    def _find_lead(self, lead_id: int) -> Optional[dict[str, Any]]:
        for lead in self._cache.leads:
            if int(lead.get("id", 0)) == lead_id:
                return lead
        return None

    # ─── sequence timeline ─────────────────────────────────────────────────────

    @staticmethod
    def _build_sequence_timeline(lead: dict[str, Any]) -> Panel:
        table = Table.grid(padding=(0, 1))
        table.add_column()  # status icon
        table.add_column()  # step label
        table.add_column()  # sent date
        table.add_column()  # subject

        step_labels = {1: "Step 1", 2: "Step 2", 3: "Step 3", 4: "Step 4", 5: "Step 5"}
        current_step = int(lead.get("email_sequence_step") or 0)
        last_sent = lead.get("last_email_sent_at", "")
        lead_id = int(lead.get("id", 0))

        for s in range(1, 6):
            if s < current_step:
                status_icon = "✓"
            elif s == current_step:
                status_icon = "⏳"
            else:
                status_icon = "○"

            if s == current_step and last_sent:
                sent_at = last_sent[:10]
            else:
                sent_at = "—"

            if s <= current_step and lead_id:
                subject = get_subject_variant(s, lead_id)
            else:
                subject = "—"

            table.add_row(status_icon, step_labels[s], sent_at, subject)

        return Panel(table, title="SEQUENCE TIMELINE", border_style="magenta")

    # ─── render ───────────────────────────────────────────────────────────────

    def render(self, console: Console) -> None:
        lead = self._find_lead(self._lead_id)

        if self._flash:
            console.print(f"[yellow]{self._flash}[/yellow]")
            self._flash = None

        if lead is None:
            console.print(f"[red]Lead {self._lead_id} not found[/red]")
            return

        detail_panels = make_lead_detail_panel(lead)
        sequence_panel = self._build_sequence_timeline(lead)

        for p in detail_panels:
            console.print(p)
        console.print(sequence_panel)

    # ─── key handling ─────────────────────────────────────────────────────────

    def handle_key(self, key: str) -> "None | str":
        if key == "q":
            return "pop"
        elif key == "r":
            self._mark_replied()
            return None
        elif key == "s":
            self._stop_sequence()
            return None
        return None

    def _mark_replied(self) -> None:
        update_lead(str(self._lead_id), status="replied", email_sequence_step=-1)
        self._cache.refresh()
        self._flash = "[green]Marked replied[/green]"

    def _stop_sequence(self) -> None:
        update_lead(str(self._lead_id), email_sequence_step=-1)
        self._cache.refresh()
        self._flash = "[yellow]Sequence stopped[/yellow]"
