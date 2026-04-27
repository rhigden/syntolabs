"""MetricsScreen — displays engagement metrics using the shared DataCache."""

from __future__ import annotations

from typing import Any

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from email_bud.shared.cache import DataCache


def _build_metrics(leads: list[dict[str, Any]]) -> tuple[Table, dict[str, Any]]:
    """Build engagement metrics table from leads list. Pure function."""
    total_opens = sum(int(l.get("open_count") or 0) for l in leads)
    total_clicks = sum(int(l.get("click_count") or 0) for l in leads)
    total_replies = sum(1 for l in leads if l.get("status") == "replied")
    sent_count = sum(1 for l in leads if l.get("status") == "sent")
    open_rate = f"{total_opens / sent_count * 100:.1f}%" if sent_count else "0%"
    click_rate = f"{total_clicks / sent_count * 100:.1f}%" if sent_count else "0%"
    reply_rate = f"{total_replies / sent_count * 100:.1f}%" if sent_count else "0%"

    t = Table(title="ENGAGEMENT", show_header=True)
    t.add_column("Metric", style="cyan")
    t.add_column("Total", style="bold")
    t.add_column("Rate", style="green")
    t.add_row("Opens", str(total_opens), open_rate)
    t.add_row("Clicks", str(total_clicks), click_rate)
    t.add_row("Replies", str(total_replies), reply_rate)

    counts = {
        "sent": sent_count,
        "opens": total_opens,
        "clicks": total_clicks,
        "replies": total_replies,
    }
    return t, counts


class MetricsScreen:
    """Engagement metrics dashboard — reads from shared DataCache.

    Keys:
        q       Pop screen and return to launcher
        R       Refresh cache
    """

    __slots__ = ("_cache", "_table", "_counts")

    def __init__(self, cache: DataCache) -> None:
        self._cache = cache
        self._table: Table | None = None
        self._counts: dict[str, Any] = {}

    # ─── render ──────────────────────────────────────────────────────────────

    def render(self, console: Console) -> None:
        leads = self._cache.leads
        self._table, self._counts = _build_metrics(leads)

        console.print("\n")
        console.print(
            Panel(
                self._table,
                border_style="green",
                title="[dim]q — back to launcher[/dim]",
                title_align="center",
            )
        )
        console.print(
            f"\n[dim]Sent: {self._counts['sent']}  "
            f"Opens: {self._counts['opens']}  "
            f"Clicks: {self._counts['clicks']}  "
            f"Replies: {self._counts['replies']}[/dim]"
        )
        console.print("\n[dim]A/B subject performance: coming in v2[/dim]")

    # ─── key handling ────────────────────────────────────────────────────────

    def handle_key(self, key: str) -> "None | str":
        if key == "q":
            return "pop"
        if key == "R":
            self._cache.refresh()
            return None
        return None
