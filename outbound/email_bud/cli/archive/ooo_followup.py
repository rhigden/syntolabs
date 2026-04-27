#!/usr/bin/env python3
"""
ooo_followup.py — Syntolabs OOO Auto-Resume

Checks data/ooo_followups.json for leads who should be back from OOO.
Sends a warm "welcome back" follow-up and removes them from the queue.

Usage:
    python3 scripts/ooo_followup.py        # check and send due follow-ups
    DRY_RUN=true python3 scripts/ooo_followup.py  # preview only
"""

from __future__ import annotations

import json
import logging
import os
import sys
from datetime import timezone, datetime, timedelta
from pathlib import Path
from typing import Any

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

from email_bud.data import get_lead_by_email, update_lead
from email_bud.send import send_email
from email_bud.shared.base import is_dry_run
from email_bud.shared.pii import mask_email

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)-8s %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
log = logging.getLogger(__name__)

def _now():
    return datetime.now(timezone.utc)
DRY_RUN = is_dry_run()

OOO_FILE = Path(__file__).parent.parent / "data" / "ooo_followups.json"


def _load_ooo() -> list[dict[str, Any]]:
    if not OOO_FILE.exists():
        return []
    try:
        return json.loads(OOO_FILE.read_text())
    except Exception as _exc:
        log.warning("Error (returning fallback): %s", _exc)
        return []


def _save_ooo(entries: list[dict[str, Any]]) -> None:
    OOO_FILE.parent.mkdir(parents=True, exist_ok=True)
    OOO_FILE.write_text(json.dumps(entries, indent=2))


def _parse_return_date(date_str: str) -> datetime | None:
    """Try to parse a return date string into a datetime."""
    formats = ["%B %d", "%d %B", "%B %d%Y", "%d %B %Y", "%m/%d", "%m/%d/%Y"]
    date_str = date_str.strip()
    for fmt in formats:
        try:
            # Try current year first
            naive = datetime.strptime(date_str + " " + str(_now().year), fmt + " %Y")
            # If the date is far in the past, assume next year
            if naive < _now() - timedelta(days=30):
                naive = datetime.strptime(date_str + " " + str(_now().year + 1), fmt + " %Y")
            return naive
        except ValueError:
            continue
    return None


def _send_ooo_followup(lead: dict[str, Any]) -> bool:
    """Send the OOO return follow-up email to a lead."""
    email = lead.get("email", "").strip()
    name = lead.get("name", "")
    first_name = name.split()[0] if name else "there"

    subject = "Back to this whenever you're ready"
    body = f"""{first_name},

Hope you had a good trip. Back to this whenever you're ready.

If it ever makes sense to fix the ops chaos — I'm still here.

Rhigden
Syntolabs"""

    idempotency_key = f"ooo-followup-{lead.get('id')}-{int(_now().timestamp())}"

    try:
        result = send_email(
            to=email,
            subject=subject,
            body=body,
            idempotency_key=idempotency_key,
        )
        sent_id = result.get("id", "")
        log.info(f"[{lead.get('id')}] OOO follow-up sent to {mask_email(email)} (msg_id={sent_id})")
        return True
    except Exception as e:
        log.error(f"[{lead.get('id')}] OOO follow-up failed for {mask_email(email)}: {e}")
        return False


def run() -> dict[str, int]:
    """Process all OOO entries that are due."""
    results = {"sent": 0, "skipped": 0, "errors": 0}

    entries = _load_ooo()
    if not entries:
        log.info("No OOO follow-ups pending.")
        return results

    # Remove entries older than 90 days (stale)
    cutoff = _now() - timedelta(days=90)
    active: list[dict[str, Any]] = []
    for entry in entries:
        scheduled = entry.get("scheduled_at", "")
        if scheduled:
            try:
                sched_dt = datetime.fromisoformat(scheduled.replace("Z", "+00:00"))
                sched_dt = sched_dt.replace(tzinfo=None)
                if sched_dt < cutoff:
                    log.info(f"Removing stale OOO entry for {entry.get('email')}")
                    continue
            except Exception as _exc:

                log.warning("Suppressed error: %s", _exc)
        active.append(entry)

    remaining: list[dict[str, Any]] = []
    for entry in active:
        return_str = entry.get("return_date", "")
        if not return_str:
            remaining.append(entry)
            continue

        return_dt = _parse_return_date(return_str)
        if return_dt is None:
            # Can't parse date — skip but keep in queue
            remaining.append(entry)
            continue

        # Follow up 1 day after return date
        due_date = return_dt + timedelta(days=1)

        if _now() < due_date:
            remaining.append(entry)
            continue

        # Due — send follow-up
        email = entry.get("email", "")
        lead = get_lead_by_email(email) if email else None

        if DRY_RUN:
            log.info(f"[DRY RUN] Would send OOO follow-up to {mask_email(email)} (return: {return_str})")
            remaining.append(entry)
            results["skipped"] += 1
            continue

        if not lead:
            log.warning(f"[OOO] Lead not found for {mask_email(email)} — removing from queue")
            # Don't re-add
            continue

        if _send_ooo_followup(lead):
            results["sent"] += 1
            # Remove from queue after successful send
        else:
            results["errors"] += 1
            remaining.append(entry)

    _save_ooo(remaining)
    return results


def main() -> None:
    log.info(f"{'='*60}")
    log.info(f"Syntolabs OOO Follow-up Runner — {_now().isoformat()}")
    log.info(f"DRY_RUN={DRY_RUN}")
    log.info(f"{'='*60}")

    if DRY_RUN:
        log.info("DRY RUN — no follow-ups will be sent")

    results = run()

    log.info(f"{'='*60}")
    log.info(f"Done — sent={results['sent']}  skipped={results['skipped']}  errors={results['errors']}")
    log.info(f"{'='*60}")


if __name__ == "__main__":
    main()
