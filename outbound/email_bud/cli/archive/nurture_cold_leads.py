#!/usr/bin/env python3
"""
nurture_cold_leads.py — Syntolabs Nurture Sequences for Sequence-Complete Leads

Finds leads at step 4 with status="sequence_complete" where the cold sequence
finished and no reply after 3 days. Sends a 3-email nurture sequence with
different angles:

  1. "Agency ops case study" — brief story about a similar agency
  2. "Customer story / social proof" — a proof point
  3. "Quick audit result" — offer a mini-audit as a low-commitment entry

Each nurture email:
  - Has a different subject from the original step 4 email
  - Is shorter and warmer than the cold sequence
  - Includes a one-line CTA (not "book a call")
  - Sets awaiting_reply_from_us=False (not expecting a reply)

Requirements:
  - Only leads at step 4, status="sequence_complete" (not replied, not suppressed)
  - At least 3 days since step 4 was sent
  - Track nurture_sequence_sent=True on the lead
  - Don't send if lead already received any nurture (nurture_sequence_sent=True)

Usage:
    python3 scripts/nurture_cold_leads.py
    DRY_RUN=true python3 scripts/nurture_cold_leads.py

Cron (daily):
    0 9 * * * cd ~/Desktop/system && .venv/bin/python3 scripts/nurture_cold_leads.py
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

from email_bud.data import get_all_leads, update_lead
from email_bud.send import send_email
from email_bud.shared.base import is_dry_run
from email_bud.shared.pii import mask_email

def _now():
    return datetime.now(timezone.utc)
DRY_RUN = is_dry_run()

DATA_DIR = Path(__file__).parent.parent / "data"

_file_handler = logging.FileHandler(DATA_DIR / "nurture_cold_leads.log", encoding="utf-8")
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

CAL_BOOKING_URL = os.getenv("CAL_BOOKING_URL", "https://cal.com/rhigden-sonam-sherpa/discovery-call")
STEP4_SUBJECTS = ["last thing"]  # The step 4 subject(s) from the cold sequence


# ── Nurture Email Templates ────────────────────────────────────────────────────

def _nurture_email_1(lead: dict[str, str]) -> tuple[str, str]:
    """Agency ops case study angle — brief story about a similar agency.

    Returns (subject, body).
    """
    first = lead.get("name", "there").split()[0]
    company = lead.get("company", "your agency")

    subject = "The agency that stopped drowning in proposals"
    body = f"""{first},

Not a pitch — just a story.

There was an agency in Nashville — 6 people, doing good work, losing deals they should have won. Proposals were taking 3 days. Leads were going cold before anyone followed up. Friday afternoons were eaten by client reports.

Eight weeks after we rebuilt their ops layer: proposals down to 10 minutes, leads followed up in under an hour, Friday afternoons free.

No extra headcount. Just better systems.

{company} probably has the same leaks. Most agencies do.

Thought this might be useful: [link to a relevant resource or case study snippet]

Rhigden
Syntolabs"""

    return subject, body


def _nurture_email_2(lead: dict[str, str]) -> tuple[str, str]:
    """Customer story / social proof angle — a proof point.

    Returns (subject, body).
    """
    first = lead.get("name", "there").split()[0]
    company = lead.get("company", "your agency")

    subject = "One number from our last client"
    body = f"""{first},

One of our clients — a 4-person demand gen agency — was spending 8 hours a week on outbound manually.

They now run the same outbound volume on autopilot. The founder uses the time to focus on closing rather than prospecting.

The specific number: their qualified conversation volume went up 40% in 6 weeks. Not from more outreach — from actually following up on the outreach they were already doing.

If {company} has outbound that goes nowhere, that part's probably the fix.

Thought this might be useful to know: [brief case study or proof line]

Rhigden
Syntolabs"""

    return subject, body


def _nurture_email_3(lead: dict[str, str]) -> tuple[str, str]:
    """Quick audit result angle — offer a mini-audit as a low-commitment entry.

    Returns (subject, body).
    """
    first = lead.get("name", "there").split()[0]
    company = lead.get("company", "your agency")

    subject = "The one thing I'd fix for [company] if I could"
    # Note: subject line with [company] will get personalized below
    subject_personalized = f"The one thing I'd fix for {company} if I could"

    body = f"""{first},

I spent 15 minutes thinking about {company} after our last exchange.

If I could change one thing in your ops right now, it would be [specific observation based on enrichment — e.g., "the gap between when a lead comes in and when someone touches it."]

It's probably costing you more than you think.

I can put together a 5-point mini-audit — free, no prep needed from you, takes 15 minutes of my time. I'll tell you exactly what I'd fix and in what order.

No pitch. Just the answer.

Interested? Reply and I'll send it over.

Rhigden
Syntolabs"""

    return subject_personalized, body


NURTURE_EMAILS = [
    _nurture_email_1,
    _nurture_email_2,
    _nurture_email_3,
]


# ── Helpers ────────────────────────────────────────────────────────────────────


def _idempotency_key(lead_id: str, step: int) -> str:
    return f"nurture-lead-{lead_id}-step-{step}"


def _is_suppressed_or_replied(lead: dict[str, str]) -> bool:
    status = lead.get("status", "").strip().lower()
    return status in ("replied", "bounced", "complained", "suppressed", "closed_lost")


def _days_since_last_sent(lead: dict[str, str]) -> int | None:
    """Return days since last_email_sent_at for sequence-complete leads."""
    last_sent = lead.get("last_email_sent_at", "").strip()
    if not last_sent or last_sent in ("", "None"):
        return None
    try:
        dt = datetime.fromisoformat(last_sent.replace("Z", "+00:00"))
        return (_now() - dt.replace(tzinfo=None)).days
    except (ValueError, TypeError):
        return None


def _is_sequence_complete_with_no_reply(lead: dict[str, str]) -> bool:
    """Return True if lead is at step 4, status=sequence_complete, no reply."""
    step = lead.get("email_sequence_step", "").strip()
    status = lead.get("status", "").strip().lower()
    if step != "4":
        return False
    if status != "sequence_complete":
        return False
    # Make sure they didn't reply (status should catch this, but double-check)
    reply_at = lead.get("last_reply_at", "").strip()
    if reply_at and reply_at not in ("", "None"):
        return False
    return True


# ── Main ──────────────────────────────────────────────────────────────────────


def run() -> dict[str, int]:
    results = {"checked": 0, "sent": 0, "skipped": 0, "errors": 0}

    all_leads = get_all_leads()

    for lead in all_leads:
        results["checked"] += 1

        if not _is_sequence_complete_with_no_reply(lead):
            results["skipped"] += 1
            continue

        # Check nurture already sent
        if lead.get("nurture_sequence_sent", "").strip() == "true":
            log.debug(f"[{lead['id']}] Nurture already sent, skipping")
            results["skipped"] += 1
            continue

        # Check 3+ days since step 4 / sequence_complete
        days = _days_since_last_sent(lead)
        if days is None:
            log.debug(f"[{lead['id']}] No last_email_sent_at, skipping")
            results["skipped"] += 1
            continue
        if days < 3:
            log.debug(f"[{lead['id']}] Only {days}d since step 4 (need 3+), skipping")
            results["skipped"] += 1
            continue

        lead_id = str(lead["id"])
        email = lead.get("email", "")
        name = lead.get("name", "")
        first = name.split()[0] if name else "there"

        # Check current nurture step
        current_nurture_step = int(lead.get("nurture_sequence_step") or 0)

        # Per-step delay: nurture email 1 → 3d after step 4, email 2 → 4d after email 1,
        # email 3 → 7d after email 2. Uses last_email_sent_at as the anchor for step 1,
        # then nurture_last_sent_at for subsequent steps.
        NURTURE_DELAYS = {1: 3, 2: 4, 3: 7}  # days since previous email before sending next

        sent_count = 0
        for i, email_fn in enumerate(NURTURE_EMAILS):
            step_num = i + 1  # 1-indexed

            if step_num <= current_nurture_step:
                continue  # already sent this step

            # Delay gate: check days since last email (last_email_sent_at for step 1,
            # nurture_last_sent_at for step 2+)
            anchor_field = "last_email_sent_at" if step_num == 1 else "nurture_last_sent_at"
            anchor_ts = lead.get(anchor_field, "").strip()
            if anchor_ts and anchor_ts not in ("", "None"):
                try:
                    from datetime import timezone as _tz
                    anchor_dt = datetime.fromisoformat(anchor_ts.replace("Z", "+00:00")).replace(tzinfo=None)
                    days_since = (_now().replace(tzinfo=None) - anchor_dt).days
                    required = NURTURE_DELAYS.get(step_num, 3)
                    if days_since < required:
                        log.debug(f"[{lead_id}] Nurture step {step_num} not yet due: {days_since}d/{required}d")
                        break  # don't send later steps either
                except (ValueError, TypeError):
                    pass

            subject, body = email_fn(lead)

            if DRY_RUN:
                log.info(f"[DRY RUN] Would send nurture email {step_num}/3 to {mask_email(email)} "
                         f"(subject: {subject[:50]})")
                sent_count += 1
                continue

            try:
                send_email(
                    to=email,
                    subject=subject,
                    body=body,
                    idempotency_key=_idempotency_key(lead_id, step_num),
                )
                log.info(f"[{lead_id}] Nurture email {step_num}/3 sent to {mask_email(email)}")
                sent_count += 1

                # Record when this nurture step was sent (used for per-step delay gate)
                update_lead(
                    lead_id,
                    nurture_sequence_step=str(step_num),
                    nurture_last_sent_at=datetime.now().isoformat(),
                    awaiting_reply_from_us="False",
                )
            except Exception as e:
                log.error(f"[{lead_id}] Failed to send nurture email {step_num}: {e}")
                results["errors"] += 1

        if sent_count > 0 and not DRY_RUN:
            # Mark nurture_sequence_sent=True after all steps are sent
            # (or mark incrementally — here we mark when any are sent)
            update_lead(
                lead_id,
                nurture_sequence_sent="true",
            )

        results["sent"] += sent_count

    return results


def main() -> None:
    log.info(f"{'='*60}")
    log.info(f"Syntolabs Nurture Cold Leads — {_now().isoformat()}")
    log.info(f"DRY_RUN={DRY_RUN}")
    log.info(f"{'='*60}")

    if DRY_RUN:
        log.info("DRY RUN — no emails will be sent")

    results = run()

    log.info(f"{'='*60}")
    log.info(f"Done — checked={results['checked']}  sent={results['sent']}  "
             f"skipped={results['skipped']}  errors={results['errors']}")
    log.info(f"{'='*60}")


if __name__ == "__main__":
    main()
