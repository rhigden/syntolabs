"""StatusScreen — 5-view pipeline dashboard converted to a screen class."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from email_bud.shared.cache import DataCache
from email_bud.shared.formatter import (
    make_pipeline_panel,
    make_funnel_panel,
    make_sequence_progress,
    make_recent_replies_panel,
)

if TYPE_CHECKING:
    from email_bud.shell.screens.leads import LeadsScreen


VIEWS = ["overview", "replies", "pipeline", "funnel", "sequence"]


def _build_step_counts(leads: list[dict[str, Any]]) -> dict[int, int]:
    step_counts = {s: 0 for s in range(1, 6)}
    for lead in leads:
        if lead.get("enriched_success", "").lower() == "true":
            step = int(lead.get("email_sequence_step") or 0)
            if 1 <= step <= 5:
                step_counts[step] = step_counts[step] + 1
    return step_counts


def _make_overview(counts: dict[str, Any], leads: list[dict[str, Any]],
                   step_counts: dict[int, int], recent_count: int) -> Panel:
    """Build overview panel for the status dashboard."""
    t = Table(title="OVERVIEW", show_header=True, box=None)
    t.add_column("Metric", style="cyan")
    t.add_column("Value", style="bold")
    t.add_row("Total Leads", str(counts.get("lead", 0)))
    t.add_row("Replied (24h)", str(recent_count))
    t.add_row("Sent", str(counts.get("sent", 0)))
    t.add_row("Bounced", str(counts.get("bounced", 0)))
    t.add_row("Step 1", str(step_counts.get(1, 0)))
    t.add_row("Step 2–5", str(sum(v for k, v in step_counts.items() if k > 1)))
    return Panel(
        t,
        border_style="blue",
        title="[dim]↑↓ switch view  q quit[/dim]",
        title_align="center",
    )


class StatusScreen:
    """5-view status dashboard: overview / replies / pipeline / funnel / sequence.

    Keys:
        1-5   Jump directly to view
        up/down  Cycle through views
        Enter   Drill down on overview count row (push LeadsScreen)
        R       Refresh cache and re-render
    """

    __slots__ = ("_cache", "_current_view", "_overview_cursor")

    def __init__(self, cache: DataCache, initial_view: int = 0) -> None:
        self._cache = cache
        self._current_view = initial_view
        self._overview_cursor = 0  # row cursor in overview table (0-5)

    # ─── render ──────────────────────────────────────────────────────────────

    def render(self, console: Console) -> None:
        view_name = VIEWS[self._current_view]
        leads, counts, recent_replies = self._cache.snapshot()
        step_counts = _build_step_counts(leads)
        recent_count = len(recent_replies)

        if view_name == "overview":
            panel = _make_overview(counts, leads, step_counts, recent_count)
            console.print("\n")
            console.print(panel)
            # Hint for drill-down navigation
            console.print(
                "\n[dim]Rows with counts are selectable — ↑↓ to move, ↵ to drill down[/dim]"
            )
        elif view_name == "replies":
            panel = make_recent_replies_panel(recent_replies)
            console.print("\n")
            console.print(panel)
        elif view_name == "pipeline":
            panel = make_pipeline_panel(counts)
            console.print("\n")
            console.print(panel)
        elif view_name == "funnel":
            panel = make_funnel_panel(counts)
            console.print("\n")
            console.print(panel)
        elif view_name == "sequence":
            panel = make_sequence_progress(step_counts)
            console.print("\n")
            console.print(panel)

        console.print(
            f"\n[dim]View {self._current_view + 1}/{len(VIEWS)}: {view_name.upper()}"
            f"   ·   1-5 jump  ↑↓ cycle  ↵ drill  R refresh[/dim]"
        )

    # ─── key handling ────────────────────────────────────────────────────────

    def handle_key(self, key: str) -> "LeadsScreen | None":
        if key == "q":
            return "pop"  # type: ignore[return-value]

        # Number keys 1-5 jump directly to view
        if key in ("1", "2", "3", "4", "5"):
            self._current_view = int(key) - 1
            if self._current_view != 0:
                self._overview_cursor = 0
            return None

        # Up/down within overview table (must come BEFORE view-cycling check)
        if self._current_view == 0:
            if key == "up":
                self._overview_cursor = max(0, self._overview_cursor - 1)
                return None
            if key == "down":
                self._overview_cursor = min(5, self._overview_cursor + 1)
                return None

        # Up/down arrows cycle through views
        if key == "up":
            self._current_view = (self._current_view - 1) % len(VIEWS)
            if self._current_view != 0:
                self._overview_cursor = 0
            return None

        if key == "down":
            self._current_view = (self._current_view + 1) % len(VIEWS)
            if self._current_view != 0:
                self._overview_cursor = 0
            return None

        # Enter on overview row → drill down
        if key == "enter":
            return self._drill_down()

        # R → refresh cache
        if key == "r":
            self._cache.refresh()
            return None

        return None

    # ─── drill-down ───────────────────────────────────────────────────────────

    def _drill_down(self) -> "LeadsScreen | None":
        """Push LeadsScreen with filter based on current overview cursor row."""
        if self._current_view != 0:
            return None

        # Lazy import to avoid circular dependency
        from email_bud.shell.screens.leads import LeadsScreen, LeadsState

        # Row indices in overview table:
        # 0=Total, 1=Replied(24h), 2=Sent, 3=Bounced, 4=Step1, 5=Step2-5
        cursor = self._overview_cursor

        if cursor == 0:
            # Total leads — no filter
            return LeadsScreen(self._cache, LeadsState())
        elif cursor == 1:
            # Replied (24h) — due filter
            return LeadsScreen(self._cache, LeadsState(filter_due=True))
        elif cursor == 2:
            # Sent — pipeline stage filter
            return LeadsScreen(self._cache, LeadsState())
        elif cursor == 3:
            # Bounced — no specific filter in leads screen
            return LeadsScreen(self._cache, LeadsState())
        elif cursor == 4:
            # Step 1
            return LeadsScreen(self._cache, LeadsState(filter_step=1))
        elif cursor == 5:
            # Step 2-5 — use step=2 as starting point
            return LeadsScreen(self._cache, LeadsState(filter_step=2))

        return None
