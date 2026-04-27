#!/usr/bin/env python3
"""
export_crm.py — Syntolabs CRM Export to Excel

Exports leads.csv in an Excel-friendly format with:
- All key pipeline fields visible in columns
- Color-coded pipeline stage column (via Excel conditional formatting hint in output)
- Ready to open in Excel or Google Sheets

Usage:
    python3 scripts/export_crm.py
    python3 scripts/export_crm.py --open          # open after export
    python3 scripts/export_crm.py --leads 100      # export first 100 rows
    python3 scripts/export_crm.py --filter hot      # only hot/warm leads
"""

from __future__ import annotations

import argparse
import csv
import subprocess
import sys
import webbrowser
from datetime import datetime
from pathlib import Path

# Ensure venv
_VENV_PY = Path(__file__).parent.parent.parent / ".venv" / "bin" / "python3"
if _VENV_PY.exists() and sys.executable != str(_VENV_PY):
    import subprocess
    result = subprocess.run([str(_VENV_PY), __file__] + sys.argv[1:])
    raise SystemExit(result.returncode)

from dotenv import load_dotenv

import sys as _sys
from pathlib import Path as _Path
if __name__ == "__main__":
    _root = _Path(__file__).resolve().parent.parent.parent
    if str(_root) not in _sys.path:
        _sys.path.insert(0, str(_root))


load_dotenv(Path(__file__).parent.parent.parent / ".env")

CSV_PATH = Path(__file__).parent.parent / "data" / "leads.csv"
OUTPUT_DIR = Path(__file__).parent.parent / "data"
OUTPUT_CSV = OUTPUT_DIR / "leads_crm_export.csv"

# Columns to include in CRM export — in display order
CRM_FIELDS = [
    "id",
    "name",
    "email",
    "company",
    "status",
    "pipeline_stage",
    "mql_status",
    "total_score",
    "fit_score",
    "engagement_score",
    "email_sequence_step",
    "last_email_sent_at",
    "last_reply_at",
    "awaiting_reply_from_us",
    # Enrichment
    "enriched_website",
    "enriched_services",
    "enriched_team_size",
    "enriched_is_agency",
    "enriched_success",
    # Tracking
    "open_count",
    "click_count",
    "last_opened_at",
    "last_clicked_at",
    # Pipeline
    "audit_booked_at",
    "audit_completed_at",
    "audit_reminder_sent_at",
    "proposal_sent_at",
    "proposal_value",
    "closed_won_at",
    "closed_lost_at",
    "loss_reason",
    # CRM tasks
    "ooo_return_date",
    "nurture_sequence_sent",
    "welcome_sequence_step",
    # Dates
    "created_at",
    "updated_at",
]


def step_label(step: str) -> str:
    """Human-readable step label."""
    labels = {
        "0": "New",
        "1": "Step 1",
        "2": "Step 2",
        "3": "Step 3",
        "4": "Step 4",
        "5": "Step 5",
        "-1": "Opted Out",
    }
    return labels.get(str(step), step)


def status_label(status: str) -> str:
    """Human-readable status."""
    labels = {
        "new": "New",
        "sent": "In Sequence",
        "replied": "Replied",
        "bounced": "Bounced",
        "complained": "Complained",
        "suppressed": "Suppressed",
        "customer": "Customer",
        "ooe": "Out of Email",
    }
    return labels.get(status, status)


def pipeline_label(stage: str) -> str:
    """Human-readable pipeline stage."""
    if not stage:
        return "Lead"
    return stage.replace("_", " ").title()


def mql_label(mql: str) -> str:
    """Human-readable MQL status."""
    return mql.title() if mql else ""


def score_label(score: str) -> str:
    """Format score as integer or blank."""
    try:
        return str(int(float(score))) if score else ""
    except (ValueError, TypeError):
        return ""


def bool_label(val: str) -> str:
    """Format boolean field as Yes/No/blank."""
    if val is None:
        return ""
    return "Yes" if str(val).strip().lower() in ("true", "1", "yes") else ""


def date_label(val: str) -> str:
    """Trim ISO timestamp to YYYY-MM-DD HH:MM."""
    return val[:16] if val and val not in ("", "None") else ""


def transform_row(row: dict) -> dict:
    """Map CSV row to CRM display format."""
    return {
        "ID": row.get("id", ""),
        "Name": row.get("name", ""),
        "Email": row.get("email", ""),
        "Company": row.get("company", ""),
        "Status": status_label(row.get("status", "")),
        "Pipeline Stage": pipeline_label(row.get("pipeline_stage", "")),
        "MQL Status": mql_label(row.get("mql_status", "")),
        "Total Score": score_label(row.get("total_score", "")),
        "Fit Score": score_label(row.get("fit_score", "")),
        "Engagement Score": score_label(row.get("engagement_score", "")),
        "Sequence Step": step_label(row.get("email_sequence_step", "")),
        "Last Email Sent": date_label(row.get("last_email_sent_at", "")),
        "Last Reply": date_label(row.get("last_reply_at", "")),
        "Awaiting Reply": bool_label(row.get("awaiting_reply_from_us", "")),
        # Enrichment
        "Website": row.get("enriched_website", ""),
        "Services": row.get("enriched_services", ""),
        "Team Size": row.get("enriched_team_size", ""),
        "Is Agency": bool_label(row.get("enriched_is_agency", "")),
        "Enriched": bool_label(row.get("enriched_success", "")),
        # Tracking
        "Opens": score_label(row.get("open_count", "")),
        "Clicks": score_label(row.get("click_count", "")),
        "Last Opened": date_label(row.get("last_opened_at", "")),
        "Last Clicked": date_label(row.get("last_clicked_at", "")),
        # Pipeline
        "Audit Booked": date_label(row.get("audit_booked_at", "")),
        "Audit Done": bool_label(row.get("audit_completed_at", "")),
        "Reminder Sent": bool_label(row.get("audit_reminder_sent_at", "")),
        "Proposal Sent": date_label(row.get("proposal_sent_at", "")),
        "Proposal Value": row.get("proposal_value", ""),
        "Closed Won": date_label(row.get("closed_won_at", "")),
        "Closed Lost": date_label(row.get("closed_lost_at", "")),
        "Loss Reason": row.get("loss_reason", "").replace("_", " ").title(),
        # Sequence state
        "OOO Return Date": date_label(row.get("ooo_return_date", "")),
        "Nurture Sent": bool_label(row.get("nurture_sequence_sent", "")),
        "Welcome Step": score_label(row.get("welcome_sequence_step", "")),
        # Meta
        "Created": date_label(row.get("created_at", "")),
        "Updated": date_label(row.get("updated_at", "")),
    }


def get_display_fields() -> list[str]:
    """Return ordered list of display field names."""
    return list(transform_row({}).keys())


def export(filters: str | None = None, limit: int | None = None) -> str:
    """Export leads to CRM CSV.

    Args:
        filters: 'hot' | 'warm' | 'replied' | 'in_sequence' | None
        limit: Max rows to export (None = all)

    Returns:
        Path to exported file.
    """
    with open(CSV_PATH, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        rows = list(reader)

    # Apply filters
    if filters == "hot":
        rows = [r for r in rows if int(r.get("total_score", 0) or 0) >= 100]
    elif filters == "warm":
        rows = [r for r in rows if 70 <= int(r.get("total_score", 0) or 0) < 100]
    elif filters == "replied":
        rows = [r for r in rows if r.get("status", "").strip().lower() == "replied"]
    elif filters == "in_sequence":
        rows = [r for r in rows if r.get("status", "").strip().lower() in ("new", "sent")]
    elif filters == "action_needed":
        rows = [
            r for r in rows
            if r.get("status", "").strip().lower() in ("new", "sent")
            and r.get("awaiting_reply_from_us", "").strip().lower() == "true"
        ]

    if limit:
        rows = rows[:limit]

    transformed = [transform_row(r) for r in rows]

    OUTPUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = get_display_fields()

    with open(OUTPUT_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, quoting=csv.QUOTE_ALL)
        writer.writeheader()
        writer.writerows(transformed)

    return str(OUTPUT_CSV)


def print_summary():
    """Print a summary of the exported leads."""
    with open(CSV_PATH, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        rows = list(reader)

    total = len(rows)
    by_stage: dict[str, int] = {}
    by_status: dict[str, int] = {}
    hot = warm = 0

    for r in rows:
        stage = r.get("pipeline_stage", "lead") or "lead"
        status = r.get("status", "new") or "new"
        score = int(r.get("total_score", 0) or 0)

        by_stage[stage] = by_stage.get(stage, 0) + 1
        by_status[status] = by_status.get(status, 0) + 1
        if score >= 100:
            hot += 1
        elif score >= 70:
            warm += 1

    print(f"\n{'='*50}")
    print(f"CRM Export — {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    print(f"{'='*50}")
    print(f"Total leads:  {total}")
    print(f"Hot (≥100):  {hot}")
    print(f"Warm (70-99):{warm}")
    print(f"\nBy Pipeline Stage:")
    for stage, count in sorted(by_stage.items()):
        print(f"  {stage:<20} {count}")
    print(f"\nBy Status:")
    for status, count in sorted(by_status.items()):
        print(f"  {status:<20} {count}")
    print(f"\nOutput: {OUTPUT_CSV}")
    print(f"\nFilter options: --filter hot|warm|replied|in_sequence|action_needed")
    print(f"{'='*50}\n")


def main():
    parser = argparse.ArgumentParser(description="Export leads to Excel-friendly CRM CSV")
    parser.add_argument("--open", "-o", action="store_true", help="Open file after export")
    parser.add_argument("--filter", "-f", choices=["hot", "warm", "replied", "in_sequence", "action_needed"], help="Filter leads before export")
    parser.add_argument("--limit", "-l", type=int, help="Limit to N leads")
    args = parser.parse_args()

    path = export(filters=args.filter, limit=args.limit)
    print_summary()

    if args.open:
        webbrowser.open(f"file://{path}")


if __name__ == "__main__":
    main()
