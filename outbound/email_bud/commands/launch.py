"""Interactive TUI launcher for Syntolabs Email Ops."""

import subprocess
import sys
from pathlib import Path
from typing import Any

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from email_bud.shared.terminal import (
    enter_raw_mode, exit_raw_mode,
    enter_altscreen, exit_altscreen, read_key, clear_screen,
)

LAUNCHER_ITEMS = [
    {"emoji": "[SEND]", "label": "Send Emails", "cmd": "send"},
    {"emoji": "[STATUS]", "label": "Status", "cmd": "status"},
    {"emoji": "[LEADS]", "label": "View Leads", "cmd": "leads"},
    {"emoji": "[INSPECT]", "label": "Inspect Lead", "cmd": "lead"},
    {"emoji": "[METRICS]", "label": "Metrics", "cmd": "metrics"},
    {"emoji": "[ENRICH]", "label": "Enrich", "cmd": "enrich"},
    {"emoji": "[EXPORT]", "label": "Export", "cmd": "export"},
    {"emoji": "[PREVIEW]", "label": "Preview Emails", "cmd": "preview"},
    {"emoji": "[REPLIED]", "label": "Mark Replied", "cmd": "mark-replied"},
]

COLS = 2
LAUNCHER_DIR = Path(__file__).parent.parent.parent


def _render(console: Console, selected: int) -> None:
    console.print("\n" * 2)
    console.print("[bold cyan]SYNTO LABS  ·  Email Ops[/bold cyan]\n")

    table = Table.grid(padding=(0, 4), pad_edge=False)
    for i in range(0, len(LAUNCHER_ITEMS), COLS):
        row = []
        for j in range(COLS):
            idx = i + j
            if idx < len(LAUNCHER_ITEMS):
                item = LAUNCHER_ITEMS[idx]
                num = idx
                if num == selected:
                    row.append(f"[bold yellow]> {item['emoji']}  {item['label']}[/bold yellow]")
                else:
                    row.append(f"  {item['emoji']}  {item['label']}")
            else:
                row.append("")
        table.add_row(*row)

    panel = Panel(
        table,
        border_style="blue",
        title="[dim]↑ ↓ navigate  ↵ select  q quit[/dim]",
        title_align="center",
    )
    console.print(panel)
    console.print("")


def _run_subcommand(cmd: str) -> None:
    """Run a subcommand via subprocess."""
    venv_python = LAUNCHER_DIR / ".venv" / "bin" / "python3"
    run_py = str(LAUNCHER_DIR / "email_bud" / "run.py")
    if cmd == "lead" or cmd == "mark-replied":
        console = Console()
        console.print("\n[bold]Enter lead ID:[/bold] ", end="")
        sys.stdout.flush()
        lead_id = sys.stdin.readline().strip()
        if not lead_id:
            return
        try:
            lead_id_int = int(lead_id)
        except ValueError:
            console.print(f"[red]Invalid lead ID: {lead_id!r} — must be an integer[/red]")
            return
        subprocess.run([str(venv_python), run_py, cmd, str(lead_id_int)])
    else:
        subprocess.run([str(venv_python), run_py, cmd])


def run(args: Any) -> None:
    console = Console()
    selected = 0
    total = len(LAUNCHER_ITEMS)

    # Enter raw mode and alternate screen
    old_term, is_tty = enter_raw_mode()
    enter_altscreen()

    try:
        while True:
            clear_screen()
            _render(console, selected)

            key = read_key()
            if key == "q":
                break
            elif key == "up":
                selected = (selected - COLS) % total
            elif key == "down":
                selected = (selected + COLS) % total
            elif key == "left":
                selected = (selected - 1) % total
            elif key == "right":
                selected = (selected + 1) % total
            elif key == "enter":
                # Restore terminal to canonical mode for subprocess
                # (subprocess inherits raw stdin, which breaks readline()).
                exit_raw_mode(old_term, is_tty)
                exit_altscreen()
                sys.stdout.flush()
                _run_subcommand(LAUNCHER_ITEMS[selected]["cmd"])
                enter_altscreen()
                old_term, is_tty = enter_raw_mode()
    except (KeyboardInterrupt, EOFError):
        pass
    finally:
        exit_altscreen()
        exit_raw_mode(old_term, is_tty)
