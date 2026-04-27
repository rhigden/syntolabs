from datetime import datetime
from typing import Any

from rich.table import Table
from rich.panel import Panel


def make_pipeline_panel(data: dict[str, Any]) -> Panel:
    """Build a pipeline summary table wrapped in a Panel."""
    table = Table.grid(padding=(0, 2))
    table.add_column(justify="center")
    table.add_column(justify="center")
    stages = [("lead", "Lead"), ("mql", "MQL"), ("sql", "SQL"),
              ("opp", "Opp"), ("closed_won", "Won"), ("closed_lost", "Lost")]
    for key, label in stages:
        table.add_row(label, str(data.get(key, 0)))
    return Panel(table, title="PIPELINE", border_style="blue")


def make_funnel_panel(data: dict[str, Any]) -> Panel:
    """Build an email funnel summary table wrapped in a Panel."""
    table = Table.grid(padding=(0, 2))
    table.add_column(justify="center")
    table.add_column(justify="center")
    cols = [("ready", "Ready"), ("sent", "Sent"),
            ("replied", "Replied"), ("bounced", "Bounced")]
    for key, label in cols:
        table.add_row(label, str(data.get(key, 0)))
    return Panel(table, title="EMAIL FUNNEL", border_style="green")


def make_sequence_progress(steps: dict[int, int]) -> Panel:
    table = Table.grid(padding=(0, 1))
    table.add_column()
    table.add_column(justify="right")
    max_val = max(steps.values()) if steps else 1
    for step in range(1, 6):
        count = steps.get(step, 0)
        bar_len = int((count / max_val) * 20) if max_val > 0 else 0
        bar = "█" * bar_len + "░" * (20 - bar_len)
        table.add_row(f"Step {step}", f"{bar}  {count}")
    return Panel(table, title="SEQUENCE PROGRESS", border_style="yellow")


def make_lead_row(lead: dict[str, Any], num: int) -> dict[str, Any]:
    return {
        "num": num,
        "name": lead.get("name", ""),
        "company": lead.get("company", ""),
        "fit": lead.get("fit_score", 0),
        "eng": lead.get("engagement_score", 0),
        "mql": lead.get("mql_status", ""),
    }


def make_leads_table(rows: list[dict[str, Any]]) -> Table:
    table = Table()
    table.add_column("#", justify="right")
    table.add_column("Name")
    table.add_column("Company")
    table.add_column("Fit", justify="right")
    table.add_column("Eng", justify="right")
    table.add_column("MQL")
    for r in rows:
        mql_style = {"hot": "red", "warm": "yellow",
                     "cool": "blue", "cold": "dim"}.get(r["mql"], "")
        table.add_row(
            str(r["num"]), r["name"], r["company"],
            str(r["fit"]), str(r["eng"]), f"[{mql_style}]{r['mql']}[/{mql_style}]"
        )
    return table


def make_lead_detail_panel(lead: dict[str, Any]) -> list[Panel]:
    """Build per-lead detail as a list of Panels."""
    panels = []

    # Identity
    id_table = Table.grid(padding=(0, 1))
    id_table.add_column()
    id_table.add_column()
    for k, v in [("Name", lead.get("name", "")),
                 ("Company", lead.get("company", "")),
                 ("Email", lead.get("email", "")),
                 ("Status", lead.get("status", "")),
                 ("Step", f"{lead.get('email_sequence_step', 0)} / 5"),
                 ("Fit", str(lead.get("fit_score", 0))),
                 ("Engagement", str(lead.get("engagement_score", 0))),
                 ("Total", str(lead.get("total_score", 0))),
                 ("MQL", str(lead.get("mql_status", ""))),
                 ("Pipeline", str(lead.get("pipeline_stage", "")))]:
        id_table.add_row(k, str(v))
    panels.append(Panel(id_table, title=f"LEAD {lead.get('id')}", border_style="blue"))

    # Engagement
    eng_table = Table.grid(padding=(0, 1))
    eng_table.add_column()
    eng_table.add_column()
    for k, v in [("Opens", str(lead.get("open_count", 0))),
                 ("Clicks", str(lead.get("click_count", 0))),
                 ("Last Open", str(lead.get("last_opened_at", "—"))),
                 ("Replies", "1" if lead.get("last_reply_at") else "0"),
                 ("Last Reply", str(lead.get("last_reply_at", "—")))]:
        eng_table.add_row(k, v)
    panels.append(Panel(eng_table, title="ENGAGEMENT", border_style="green"))

    return panels


def make_recent_replies_panel(replies: list[dict[str, Any]]) -> Panel:
    """Build Recent Replies panel for status view."""
    now = datetime.now()
    rows = []
    for lead in replies:
        last = lead.get("last_reply_at", "")
        try:
            dt = datetime.fromisoformat(last.replace("Z", "+00:00")).replace(tzinfo=None)
            delta = now - dt
            if delta.total_seconds() < 3600:
                ago = f"{int(delta.total_seconds() // 60)}m ago"
            elif delta.days > 0:
                ago = f"{delta.days}d ago"
            else:
                ago = f"{int(delta.total_seconds() // 3600)}h ago"
        except (ValueError, TypeError):
            ago = "—"

        rows.append(f"{lead.get('name', '—')}  ·  {lead.get('company', '—')}  ·  {ago}")

    if not rows:
        table = Table.grid(padding=(0, 1))
        table.add_column()
        table.add_row("[dim]No new replies in the last 24 hours[/dim]")
    else:
        table = Table.grid(padding=(0, 1))
        table.add_column()
        for row in rows:
            table.add_row(row)

    return Panel(table, title="RECENT REPLIES (24h)", border_style="magenta")

