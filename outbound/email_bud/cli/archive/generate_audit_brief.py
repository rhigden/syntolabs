#!/usr/bin/env python3
"""
generate_audit_brief.py — Syntolabs Pre-Call Audit Brief Generator

Generates a markdown brief for Rhigden before each audit call.

Trigger: lead has audit_booked_at in the next 2 hours
         AND audit_brief_generated_at is not already set.

Output: ~/Desktop/system/ops/audit-briefs/<lead_id>-<date>.md

Usage:
    python3 scripts/generate_audit_brief.py
    DRY_RUN=true python3 scripts/generate_audit_brief.py

Cron (every 30 min recommended):
    */30 * * * * cd ~/Desktop/system && .venv/bin/python3 scripts/generate_audit_brief.py
"""

from __future__ import annotations

import logging
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

# Venv enforcement
_VENV_PY = Path(__file__).parent.parent.parent / ".venv" / "bin" / "python3"
if _VENV_PY.exists() and sys.executable != str(_VENV_PY):
    import subprocess
    result = subprocess.run([str(_VENV_PY), __file__] + sys.argv[1:])
    raise SystemExit(result.returncode)

from dotenv import load_dotenv
load_dotenv(Path(__file__).parent.parent.parent / ".env")

_root = str(Path(__file__).parent.parent.parent)
if _root not in sys.path:
    sys.path.insert(0, _root)

from email_bud.data import get_all_leads, update_lead, calculate_fit_score, calculate_engagement_score
from email_bud.shared.base import is_dry_run

def _now():
    return datetime.now(timezone.utc)
DRY_RUN = is_dry_run()

DATA_DIR = Path(__file__).parent.parent / "data"
BRIEF_DIR = Path(__file__).parent.parent.parent.parent / "operations" / "audit-briefs"
BRIEF_DIR.mkdir(parents=True, exist_ok=True)

_file_handler = logging.FileHandler(DATA_DIR / "audit_brief.log", encoding="utf-8")
_file_handler.setLevel(logging.INFO)
_file_handler.setFormatter(
    logging.Formatter("%(asctime)s %(levelname)-8s %(message)s", datefmt="%Y-%m-%d %H:%M:%S")
)
_console_handler = logging.StreamHandler()
_console_handler.setLevel(logging.INFO)
_console_handler.setFormatter(
    logging.Formatter("%(asctime)s %(levelname)-8s %(message)s", datefmt="%Y-%m-%d %H:%M:%S")
)
log = logging.getLogger(__name__)
log.addHandler(_console_handler)
log.addHandler(_file_handler)
log.setLevel(logging.INFO)

# ── Helpers ───────────────────────────────────────────────────────────────────


def _format_date(ts: str | None) -> str:
    """Format ISO timestamp for display."""
    if not ts or ts in ("", "None"):
        return "—"
    try:
        dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
        return dt.strftime("%b %d, %Y")
    except (ValueError, TypeError):
        return ts


def _days_ago(ts: str | None) -> str:
    """Return 'X days ago' string for a timestamp, or '—'."""
    if not ts or ts in ("", "None"):
        return "—"
    try:
        dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
        days = (_now() - dt.replace(tzinfo=None)).days
        if days == 0:
            return "today"
        if days == 1:
            return "yesterday"
        return f"{days} days ago"
    except (ValueError, TypeError):
        return "—"


def _icp_match(enriched_is_agency: str, enriched_team_size: str, enriched_description: str) -> tuple[str, str]:
    """Return (label, reasoning) for ICP match."""
    agency = enriched_is_agency.strip().lower() == "true"
    try:
        team = int(enriched_team_size or 0)
    except ValueError:
        team = 0

    desc = enriched_description.lower()

    if agency and 2 <= team <= 10:
        return "Strong", "Agency, 2–10 people — full ICP match"
    elif agency and 11 <= team <= 25:
        return "Strong", "Agency, 11–25 people — slightly large but still ICP"
    elif agency:
        return "Moderate", f"Agency but team size ({team}) is outside typical ICP range"
    elif any(k in desc for k in ["marketing agency", "digital marketing", "lead gen", "demand gen"]):
        return "Moderate", "Description mentions marketing/lead gen but enriched_is_agency not set"
    else:
        return "Weak", "Not clearly an agency; may be outside ICP"


def _build_sequence_history(lead: dict[str, str]) -> str:
    """Build a markdown table of the sequence steps sent."""
    step = lead.get("email_sequence_step", "0").strip()
    if step in ("", "0", "-1"):
        return "No emails sent yet."

    rows = []
    for s in range(1, min(int(step) + 1, 6)):
        event = "sent"
        if lead.get("last_reply_at"):
            event = "replied"
        rows.append(f"| {s} | {event} |")

    return "| Step | Event |\n|------|-------|\n" + "\n".join(rows)


def _key_hook(lead: dict[str, str], mql_status: str) -> str:
    """Build the 2-3 sentence key hook for the call."""
    name = lead.get("name", "they").split()[0]
    company = lead.get("company", "their agency")
    enriched_desc = lead.get("enriched_description", "")
    enriched_services = lead.get("enriched_services", "")
    clicks = int(lead.get("click_count") or 0)
    opens = int(lead.get("open_count") or 0)

    hook_parts = []

    if enriched_services and len(enriched_services) < 150:
        hook_parts.append(f"{company} does {enriched_services.strip()}.")

    if enriched_desc and len(enriched_desc) < 150:
        hook_parts.append(f"{enriched_desc.strip()}")

    if opens >= 5:
        hook_parts.append(f"{name} opened {opens} emails — high awareness. They're paying attention.")
    elif opens >= 2:
        hook_parts.append(f"{name} opened {opens} emails — engaged but hasn't replied yet.")

    if clicks > 0:
        hook_parts.append(f"{clicks} click(s) indicates they're curious about the offer.")

    if mql_status == "hot":
        hook_parts.append("Marked as hot — likely has budget and urgency.")

    if not hook_parts:
        hook_parts.append(f"{name} hasn't engaged much with the cold sequence but booked an audit — intent signal.")

    return " ".join(hook_parts[:3])


def _dynamic_question(lead: dict[str, str]) -> str:
    """Build a dynamic 4th question based on engagement signals."""
    clicks = int(lead.get("click_count") or 0)
    last_clicked = lead.get("last_clicked_at", "").strip()
    last_opened = lead.get("last_opened_at", "").strip()
    step = lead.get("email_sequence_step", "0").strip()

    if clicks > 0:
        return "What stood out most from what you saw — what were you curious about?"
    if last_clicked and last_clicked not in ("", "None"):
        days = _days_ago(last_clicked)
        return f"You opened your last email {days}. What made you decide to book?"
    if last_opened and last_opened not in ("", "None"):
        return "What was the email that made you want to book this call?"
    if step in ("3", "4"):
        return "You've been through a few emails — what was the angle that landed for you?"
    return "What made you decide an ops audit was worth your time today?"


def _personalization_angle(lead: dict[str, str]) -> str:
    """Return the personalization angle if set."""
    angle = lead.get("personalization_angle", "").strip()
    if angle and len(angle) < 200:
        return angle
    return "—"


# ── Main ──────────────────────────────────────────────────────────────────────


def run() -> dict[str, int]:
    results = {"checked": 0, "generated": 0, "skipped": 0, "errors": 0}

    all_leads = get_all_leads()
    now_naive = _now().replace(tzinfo=None)

    for lead in all_leads:
        audit_booked = lead.get("audit_booked_at", "").strip()
        if not audit_booked or audit_booked in ("", "None"):
            continue

        results["checked"] += 1

        # Parse booking time
        try:
            audit_dt = datetime.fromisoformat(audit_booked.replace("Z", "+00:00"))
            audit_naive = audit_dt.replace(tzinfo=None)
        except (ValueError, TypeError):
            log.warning(f"[{lead['id']}] Could not parse audit_booked_at: {audit_booked}")
            results["errors"] += 1
            continue

        # Only briefs for audits in the next 2 hours
        window_start = now_naive
        window_end = now_naive + timedelta(hours=2)
        if not (window_start <= audit_naive <= window_end):
            continue

        # Skip if already generated
        already = lead.get("audit_brief_generated_at", "").strip()
        if already and already not in ("", "None"):
            log.debug(f"[{lead['id']}] Brief already generated at {already}, skipping")
            results["skipped"] += 1
            continue

        # Build the brief
        lead_id = str(lead["id"])
        name = lead.get("name", "Unknown")
        company = lead.get("company", "")
        email = lead.get("email", "")
        fit_score = calculate_fit_score(lead)
        eng_score = calculate_engagement_score(lead)
        mql_status = lead.get("mql_status", "unknown")
        pipeline_stage = lead.get("pipeline_stage", "unknown")
        enriched_website = lead.get("enriched_website", "—")
        enriched_services = lead.get("enriched_services", "—")
        enriched_team_size = lead.get("enriched_team_size", "—")
        enriched_is_agency = lead.get("enriched_is_agency", "")
        enriched_description = lead.get("enriched_description", "—")
        open_count = int(lead.get("open_count") or 0)
        click_count = int(lead.get("click_count") or 0)
        last_action = lead.get("last_opened_at") or lead.get("last_clicked_at") or lead.get("last_email_sent_at") or None

        icp_label, icp_reason = _icp_match(enriched_is_agency, enriched_team_size, enriched_description)
        seq_history = _build_sequence_history(lead)
        key_hook = _key_hook(lead, mql_status)
        dynamic_q = _dynamic_question(lead)
        pers_angle = _personalization_angle(lead)

        brief_date = audit_naive.strftime("%Y-%m-%d")
        brief_filename = f"{lead_id}-{brief_date}.md"
        brief_path = BRIEF_DIR / brief_filename

        brief_content = f"""## Pre-Call Brief: {name} — {company}

**Fit Score: {fit_score} ({mql_status}) | Engagement: {eng_score}**
**Current Stage: {pipeline_stage}**

### Company
- Website: {enriched_website}
- Services: {enriched_services}
- Team: {enriched_team_size}
- ICP Match: {icp_label} — {icp_reason}

### Sequence History
{seq_history}

### Key Hook for Call
{key_hook}

### Engagement Signals
- Open count: {open_count}
- Click count: {click_count}
- Last action: {_days_ago(last_action)}
- Personalization angle: {pers_angle}

### Suggested Questions
1. What's your current proposal turnaround time?
2. Where are you losing most clients — sourcing, pitching, or closing?
3. Who else is involved in the decision?
4. {dynamic_q}

### Notes
[Space for Rhigden to write during the call]
"""

        if DRY_RUN:
            log.info(f"[DRY RUN] Would save brief to {brief_path}")
            results["skipped"] += 1
            continue

        try:
            brief_path.write_text(brief_content, encoding="utf-8")
            log.info(f"[{lead_id}] Brief saved to {brief_path}")

            update_lead(lead_id, audit_brief_generated_at=_now().isoformat())
            results["generated"] += 1
        except Exception as e:
            log.error(f"[{lead_id}] Failed to write brief: {e}")
            results["errors"] += 1

    return results


def main() -> None:
    log.info(f"{'='*60}")
    log.info(f"Syntolabs Audit Brief Generator — {_now().isoformat()}")
    log.info(f"DRY_RUN={DRY_RUN}")
    log.info(f"{'='*60}")

    if DRY_RUN:
        log.info("DRY RUN — no briefs will be generated")

    results = run()

    log.info(f"{'='*60}")
    log.info(f"Done — checked={results['checked']}  generated={results['generated']}  "
             f"skipped={results['skipped']}  errors={results['errors']}")
    log.info(f"{'='*60}")


if __name__ == "__main__":
    main()
