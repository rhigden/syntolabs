"""Launcher screen — 2-column grid TUI launcher converted to a pushable screen."""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from email_bud.commands.launch import LAUNCHER_ITEMS
from email_bud.shared.base import is_dry_run
from email_bud.shared.cache import DataCache

if TYPE_CHECKING:
    from email_bud.shell.screens.enrich import EnrichScreen
    from email_bud.shell.screens.export import ExportScreen
    from email_bud.shell.screens.lead import LeadDetailScreen
    from email_bud.shell.screens.leads import LeadsScreen
    from email_bud.shell.screens.metrics import MetricsScreen
    from email_bud.shell.screens.preview import PreviewScreen
    from email_bud.shell.screens.status import StatusScreen
    from email_bud.shell.screens.send_discover import SendDiscoverScreen


COLS = 2


def _read_lead_id(console: Console) -> "LeadDetailScreen | None":
    """Prompt for lead ID and return a LeadDetailScreen."""
    sys.stdout.write("\n[bold]Enter lead ID:[/bold] ")
    sys.stdout.flush()
    lead_id = sys.stdin.readline().strip()
    if not lead_id:
        return None
    try:
        lead_id_int = int(lead_id)
    except ValueError:
        console.print(f"[red]Invalid lead ID: {lead_id!r}[/red]")
        return None
    from email_bud.shell.screens.lead import LeadDetailScreen
    return LeadDetailScreen(cache=None, lead_id=lead_id_int)  # type: ignore[arg-type]


class LauncherScreen:
    """The root screen — 2-column launcher grid.

    ``q`` on the launcher is handled specially by the shell (exits the shell
    rather than popping the stack, since the launcher is always the bottom).

    ``enter`` on a launcher item returns the corresponding screen (prompting
    for stdin input where needed, e.g. ``lead`` command).
    """

    __slots__ = ("_selected", "_cache", "_message")

    def __init__(self, cache: "DataCache") -> None:
        self._selected = 0
        self._cache = cache
        self._message: str | None = None

    # ─── render ──────────────────────────────────────────────────────────────

    def render(self, console: Console) -> None:
        if self._message:
            console.print(f"[yellow]{self._message}[/yellow]")
            self._message = None

        console.print("\n" * 2)
        console.print("[bold cyan]SYNTO LABS  ·  Email Ops[/bold cyan]\n")

        table = Table.grid(padding=(0, 4), pad_edge=False)
        for i in range(0, len(LAUNCHER_ITEMS), COLS):
            row = []
            for j in range(COLS):
                idx = i + j
                if idx < len(LAUNCHER_ITEMS):
                    item = LAUNCHER_ITEMS[idx]
                    marker = "[bold yellow]>[/bold yellow] " if idx == self._selected else "  "
                    label = f"[bold yellow]{item['emoji']}[/bold yellow]  {item['label']}"
                    row.append(f"{marker}{label}")
                else:
                    row.append("")
            table.add_row(*row)

        panel = Panel(
            table,
            border_style="blue",
            title="[dim]0-8 select  ↑↓←→ navigate  ↵ select  q quit[/dim]",
            title_align="center",
        )
        console.print(panel)
        console.print("")

    # ─── key handling ───────────────────────────────────────────────────────

    def handle_key(self, key: str) -> "LauncherScreen | None":
        """Handle arrow keys and number keys for navigation."""
        total = len(LAUNCHER_ITEMS)

        if key == "up":
            self._selected = (self._selected - COLS) % total
        elif key == "down":
            self._selected = (self._selected + COLS) % total
        elif key == "left":
            self._selected = (self._selected - 1) % total
        elif key == "right":
            self._selected = (self._selected + 1) % total
        elif key in (str(i) for i in range(9)):
            self._selected = int(key)

        return None

    def handle_enter(self, console: Console) -> "LeadDetailScreen | LeadsScreen | PreviewScreen | StatusScreen | SendDiscoverScreen | MetricsScreen | EnrichScreen | ExportScreen | None":
        """Handle Enter on the launcher — returns the screen to push, or None.

        Prompts for stdin input where needed (e.g. ``lead`` command).
        Called by the shell after handle_key returns and detects Enter.
        """
        cmd = LAUNCHER_ITEMS[self._selected]["cmd"]

        if cmd == "lead":
            lead_screen = _read_lead_id(console)
            if lead_screen is not None:
                lead_screen._cache = self._cache  # inject cache
            return lead_screen
        elif cmd == "status":
            from email_bud.shell.screens.status import StatusScreen
            return StatusScreen(cache=self._cache)
        elif cmd == "leads":
            from email_bud.shell.screens.leads import LeadsScreen
            return LeadsScreen(cache=self._cache)
        elif cmd == "preview":
            from email_bud.shell.screens.preview import PreviewScreen
            return PreviewScreen(cache=self._cache)
        elif cmd == "send":
            from email_bud.shell.screens.send_discover import SendDiscoverScreen
            from email_bud.shell.screens.send_state import SendFlowState
            return SendDiscoverScreen(cache=self._cache, state=SendFlowState(dry_run=is_dry_run()))
        elif cmd == "metrics":
            from email_bud.shell.screens.metrics import MetricsScreen
            return MetricsScreen(cache=self._cache)
        elif cmd == "enrich":
            from email_bud.shell.screens.enrich import EnrichScreen
            return EnrichScreen(cache=self._cache)
        elif cmd == "export":
            from email_bud.shell.screens.export import ExportScreen
            return ExportScreen(cache=self._cache)
        elif cmd == "mark-replied":
            self._message = "[yellow]mark-replied: use CLI — email_bud leads then press r[/yellow]"
            return None
        # No-op for unknown commands — shouldn't happen
        return None
