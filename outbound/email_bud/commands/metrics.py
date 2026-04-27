"""Interactive engagement metrics TUI."""

from typing import Any
from email_bud.data import get_all_leads
from email_bud.shared.terminal import (
    enter_raw_mode, exit_raw_mode,
    enter_altscreen, exit_altscreen, clear_screen, read_key,
)
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

console = Console()


def _build_metrics(leads: list[dict[str, Any]]) -> tuple[Table, dict[str, Any]]:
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


def run(args: Any) -> None:
    leads = get_all_leads()
    table, counts = _build_metrics(leads)

    old_term, is_tty = enter_raw_mode()
    enter_altscreen()

    try:
        while True:
            clear_screen()
            console.print("\n")
            console.print(Panel(table, border_style="green", title="[dim]q quit[/dim]", title_align="center"))
            console.print(f"\n[dim]Sent: {counts['sent']}  Opens: {counts['opens']}  Clicks: {counts['clicks']}  Replies: {counts['replies']}[/dim]")
            console.print("\n[dim]A/B subject performance: coming in v2[/dim]")

            key = read_key()
            if key == "q":
                break
    except (KeyboardInterrupt, EOFError):
        pass
    finally:
        exit_altscreen()
        exit_raw_mode(old_term, is_tty)
