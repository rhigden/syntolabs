#!/usr/bin/env python3
"""
audit_reminder.py — Syntolabs Audit Reminder Sender

Runs hourly via cron. Finds leads with an audit booked in the next 24h where
no reminder has been sent yet. Sends a reminder email and marks
`audit_reminder_sent_at` on the lead.

Usage:
    python3 scripts/audit_reminder.py
    DRY_RUN=true python3 scripts/audit_reminder.py
"""

from __future__ import annotations

import json
import logging
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

# Ensure we use the project venv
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

from email_bud.data import get_all_leads, update_lead
from email_bud.send import send_email
from email_bud.shared.base import is_dry_run
from email_bud.crm_tasks import create_task
from email_bud.shared.pii import mask_email

def _now():
    return datetime.now(timezone.utc)
DRY_RUN = is_dry_run()

DATA_DIR = Path(__file__).parent.parent / "data"
CAL_BOOKING_URL = os.getenv("CAL_BOOKING_URL", "https://cal.com/rhigden-sonam-sherpa/discovery-call")

_file_handler = logging.FileHandler(DATA_DIR / "audit_reminder.log", encoding="utf-8")
_file_handler.setLevel(logging.INFO)
_file_handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)-8s %(message)s", datefmt="%Y-%m-%d %H:%M:%S"))
_console_handler = logging.StreamHandler()
_console_handler.setLevel(logging.INFO)
_console_handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)-8s %(message)s", datefmt="%Y-%m-%d %H:%M:%S"))
log = logging.getLogger(__name__)
log.addHandler(_console_handler)
log.addHandler(_file_handler)
log.setLevel(logging.INFO)


def _format_booking_time(start_time: str) -> str:
    """Format a Calendly ISO timestamp for display in reminder emails."""
    try:
        dt = datetime.fromisoformat(start_time.replace("Z", "+00:00"))
        return dt.strftime("%A %B %d at %-I:%M%p %Z").replace("UTC", "ET")
    except (ValueError, TypeError):
        return start_time


def _send_reminder(lead: dict[str, Any], booking_time: str) -> bool:
    """Send a 24h audit reminder email to a lead."""
    first_name = (lead.get("name") or "there").split()[0]
    company = lead.get("company", "")
    email = lead.get("email", "")
    booking_display = _format_booking_time(booking_time)

    subject = "Tomorrow: your Syntolabs ops audit"
    body = f"""{first_name},

Quick reminder — we talk tomorrow.

Date & Time: {booking_display}
{ CAL_BOOKING_URL}

If something came up and you need to reschedule, just grab a new slot. No awkwardness.

See you then.

Rhigden
Syntolabs"""

    try:
        send_email(
            to=email,
            subject=subject,
            body=body,
            idempotency_key=f"audit-reminder-{lead.get('id')}-{booking_time[:10]}",
        )
        log.info(f"[{lead.get('id')}] Reminder sent to {mask_email(email)} for audit at {booking_display}")
        return True
    except Exception as e:
        log.error(f"[{lead.get('id')}] Failed to send reminder to {mask_email(email)}: {e}")
        return False


def run() -> dict[str, int]:
    """Find and send all due audit reminders."""
    results = {"checked": 0, "sent": 0, "skipped": 0, "errors": 0}

    # Look for leads in SQL stage with audit_booked_at set
    all_leads = get_all_leads()
    now_local = _now().replace(tzinfo=None)  # naive for comparison

    for lead in all_leads:
        status = lead.get("status", "").strip().lower()
        stage = lead.get("pipeline_stage", "").strip().lower()
        audit_booked = lead.get("audit_booked_at", "").strip()
        reminder_sent = lead.get("audit_reminder_sent_at", "").strip()

        if stage not in ("sql", "mql"):
            continue
        if not audit_booked or audit_booked in ("", "None"):
            continue
        if reminder_sent and reminder_sent not in ("", "None"):
            continue  # already sent

        results["checked"] += 1

        # Parse the booking time
        try:
            # audit_booked_at is stored as ISO UTC → parse and compare
            audit_dt = datetime.fromisoformat(audit_booked.replace("Z", "+00:00"))
            audit_dt_naive = audit_dt.replace(tzinfo=None)
        except (ValueError, TypeError):
            log.warning(f"[{lead.get('id')}] Could not parse audit_booked_at: {audit_booked}")
            results["errors"] += 1
            continue

        # Only remind for audits in the next 24 hours
        window_end = now_local + timedelta(hours=24)
        if not (now_local <= audit_dt_naive <= window_end):
            continue

        # Check audit_completed_at is not set (don't remind after audit is done)
        audit_completed = lead.get("audit_completed_at", "").strip()
        if audit_completed and audit_completed not in ("", "None"):
            continue

        if DRY_RUN:
            log.info(f"[DRY RUN] Would send audit reminder to {mask_email(lead.get("email", ""))} for {audit_booked}")
            results["skipped"] += 1
            continue

        success = _send_reminder(lead, audit_booked)
        if success:
            update_lead(
                str(lead.get("id")),
                audit_reminder_sent_at=_now().isoformat(),
            )
            results["sent"] += 1
            # Create a follow-up task for the call
            create_task(
                task_type="FOLLOW_UP",
                lead_id=str(lead.get("id")),
                email=lead.get("email", ""),
                name=lead.get("name", ""),
                company=lead.get("company", ""),
                note=f"Ops audit at {audit_booked}. Confirm lead showed up. Post-call: send recap + proposal or follow-up.",
            )
        else:
            results["errors"] += 1

    return results


def main() -> None:
    log.info(f"{'='*60}")
    log.info(f"Syntolabs Audit Reminder — {_now().isoformat()}")
    log.info(f"DRY_RUN={DRY_RUN}")
    log.info(f"{'='*60}")

    if DRY_RUN:
        log.info("DRY RUN — no reminders will be sent")

    results = run()

    log.info(f"{'='*60}")
    log.info(f"Done — checked={results['checked']}  sent={results['sent']}  "
             f"skipped={results['skipped']}  errors={results['errors']}")
    log.info(f"{'='*60}")


if __name__ == "__main__":
    main()
