from typing import Any, Optional
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from email_bud.data import get_all_leads
from email_bud.shared.formatter import make_lead_detail_panel
from email_bud.templates import get_subject_variant

console = Console()


def find_lead(lead_id: int) -> Optional[dict[str, Any]]:
    leads = get_all_leads()
    for lead in leads:
        if int(lead.get("id", 0)) == lead_id:
            return lead
    return None


def build_sequence_timeline(lead: dict[str, Any]) -> Panel:
    table = Table.grid(padding=(0, 1))
    table.add_column()  # status icon
    table.add_column()  # step label
    table.add_column()  # sent date
    table.add_column()  # subject

    step_labels = {
        1: "Step 1",
        2: "Step 2",
        3: "Step 3",
        4: "Step 4",
    }
    current_step = int(lead.get("email_sequence_step") or 0)
    last_sent = lead.get("last_email_sent_at", "")
    lead_id = int(lead.get("id", 0))

    for s in range(1, 5):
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


def run(args: Any) -> None:
    lead = find_lead(args.id)
    if not lead:
        console.print(f"[red]Lead {args.id} not found[/red]")
        return

    detail_panels = make_lead_detail_panel(lead)
    sequence_panel = build_sequence_timeline(lead)

    for p in detail_panels:
        console.print(p)
    console.print(sequence_panel)
