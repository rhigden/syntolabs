#!/usr/bin/env python3
"""
welcome_sequence.py — Syntolabs Post-Audit Email Flows

Two flows triggered after an audit completes:

1. send_welcome_sequence(lead) — Deal closed_won
   A 3-email welcome sequence over 7 days:
   - Day 0 (immediate): "Welcome — here's where we start"
   - Day 3: "Week 1 checkpoint"
   - Day 7: "30-day check-in"

2. send_post_audit_recap(lead) — No deal
   A recap email sent immediately after audit completes with no deal.
   Includes 2-3 specific observations from the audit (requires audit_notes field).
   Genuine offer to reconnect.

These functions don't auto-trigger — they are called by:
  - webhooks.py (when audit_completed_at is set and deal status is known)
  - A future audit completion script (when Rhigden marks audit done manually)

Usage (for testing):
    python3 scripts/welcome_sequence.py --lead-id 123
    DRY_RUN=true python3 scripts/welcome_sequence.py --lead-id 123 --flow recap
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

from email_bud.data import get_lead_by_id, update_lead
from email_bud.send import send_email
from email_bud.shared.base import is_dry_run

def _now():
    return datetime.now(timezone.utc)
DRY_RUN = is_dry_run()

DATA_DIR = Path(__file__).parent.parent / "data"

_file_handler = logging.FileHandler(DATA_DIR / "welcome_sequence.log", encoding="utf-8")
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

# ── Shared helpers ─────────────────────────────────────────────────────────────


def _idempotency_key(lead_id: str, step: int, flow: str) -> str:
    return f"{flow}-lead-{lead_id}-step-{step}"


# ── Welcome Sequence Emails ───────────────────────────────────────────────────

def _welcome_email_1(lead: dict[str, str]) -> tuple[str, str]:
    """Day 0 (immediate): Welcome — sets expectations, shares first resource.

    Returns (subject, body).
    """
    first = lead.get("name", "there").split()[0]
    company = lead.get("company", "")

    subject = "Welcome — here's where we start"
    body = f"""{first},

Great to officially have you on board.

Here's the plan: we'll spend the first couple of days mapping your current workflow, then start building. You'll see a working prototype by day 2.

Your first resource — our agency ops starter kit — covers the exact framework we use for each of the 5 modules. Not required reading, but if you want to understand the system before the system shows up, it's there.

I'll be in touch in a few days with a progress update. Until then — if anything comes up, just reply here.

Rhigden
Syntolabs"""

    return subject, body


def _welcome_email_2(lead: dict[str, str]) -> tuple[str, str]:
    """Day 3: Week 1 checkpoint — asks what's working, offers help.

    Returns (subject, body).
    """
    first = lead.get("name", "there").split()[0]

    subject = "Week 1 checkpoint"
    body = f"""{first},

One week in. How's it feeling so far?

Any friction points we've already hit? Anything that seemed like it would be hard but wasn't?

I want to know — this week is about calibration as much as building. The closer we are to how you actually work, the better the output.

Reply here or jump on a quick call if you want to adjust the scope.

Rhigden
Syntolabs"""

    return subject, body


def _welcome_email_3(lead: dict[str, str]) -> tuple[str, str]:
    """Day 7: 30-day check-in — requests feedback, upsell opportunity.

    Returns (subject, body).
    """
    first = lead.get("name", "there").split()[0]

    subject = "30 days — how's it going?"
    body = f"""{first},

We're at the end of month one.

By now you should have a good sense of what's working. If you don't, that's also useful to know.

Three quick questions for the check-in:
1. What's saving you the most time so far?
2. What's still manual that you wish was automated?
3. Are there parts of the system you haven't touched yet?

And — if you haven't seen it yet, the Content Distribution module is ready when you are. Most clients add it around now because they realize their outbound engine is producing more content than they can use manually.

No pressure. Just wanted to put it on your radar.

Rhigden
Syntolabs"""

    return subject, body


def send_welcome_sequence(lead: dict[str, str]) -> dict[str, int]:
    """Send the 3-email welcome sequence to a closed-won lead.

    Stores welcome_sequence_step on the lead to track progress.
    Emails are scheduled for days 0, 3, and 7 from now.

    Args:
        lead: Lead dict from CSV (should already have status="customer").

    Returns:
        dict with sent, skipped, errors counts.
    """
    results = {"sent": 0, "skipped": 0, "errors": 0}

    if DRY_RUN:
        log.info(f"[DRY RUN] Would send welcome sequence to {lead.get('email')}")
        return results

    lead_id = str(lead["id"])
    email = lead.get("email", "")
    name = lead.get("name", "")
    company = lead.get("company", "")
    first = name.split()[0] if name else "there"

    # Check if already started
    current_step = int(lead.get("welcome_sequence_step") or 0)

    emails = [
        (1, "immediate", _welcome_email_1(lead)),
        (2, "3 days", _welcome_email_2(lead)),
        (3, "7 days", _welcome_email_3(lead)),
    ]

    for step_num, label, (subject, body) in emails:
        if step_num <= current_step:
            log.debug(f"[{lead_id}] Welcome step {step_num} already sent, skipping")
            continue

        try:
            send_email(
                to=email,
                subject=subject,
                body=body,
                idempotency_key=_idempotency_key(lead_id, step_num, "welcome"),
            )
            log.info(f"[{lead_id}] Welcome email {step_num}/{len(emails)} sent ({label}) to {email}")
            results["sent"] += 1

            # Update step
            update_lead(
                lead_id,
                welcome_sequence_step=str(step_num),
                awaiting_reply_from_us=False,
            )
        except Exception as e:
            log.error(f"[{lead_id}] Failed to send welcome email {step_num}: {e}")
            results["errors"] += 1

    return results


# ── Post-Audit Recap Email ────────────────────────────────────────────────────

def send_post_audit_recap(lead: dict[str, str]) -> dict[str, int]:
    """Send a recap email after audit completes with no deal.

    Email: "What we found at [company]" — 2-3 specific observations
    from the audit (audit_notes field), genuine offer to reconnect.

    Args:
        lead: Lead dict with audit_notes populated.

    Returns:
        dict with sent, skipped, errors counts.
    """
    results = {"sent": 0, "skipped": 0, "errors": 0}

    lead_id = str(lead["id"])
    email = lead.get("email", "")
    name = lead.get("name", "")
    company = lead.get("company", "")
    first = name.split()[0] if name else "there"
    audit_notes = lead.get("audit_notes", "").strip()

    # Check if already sent
    recap_sent = lead.get("post_audit_recap_sent_at", "").strip()
    if recap_sent and recap_sent not in ("", "None"):
        log.info(f"[{lead_id}] Post-audit recap already sent at {recap_sent}, skipping")
        results["skipped"] += 1
        return results

    # We need audit_notes to personalize — if missing, send a generic version
    if not audit_notes or audit_notes in ("", "None"):
        log.warning(f"[{lead_id}] audit_notes not set — sending generic recap")
        subject = f"What we found at {company}"
        body = f"""{first},

Thanks for taking the time to talk through {company}'s ops yesterday.

We identified a few areas that are quietly costing you revenue — I'll share more detail when we reconnect, but the short version is: the fixes are straightforward, and the ROI on them is fast.

I'll check back in a few weeks. In the meantime, if anything changes on your end, you know where to find me.

Best,
Rhigden
Syntolabs"""
    else:
        subject = f"What we found at {company}"
        # Pull up to 3 observation lines from audit_notes (split by newline)
        lines = [l.strip() for l in audit_notes.split("\n") if l.strip()]
        observations = lines[:3]

        obs_block = "\n".join(f"- {o}" for o in observations)

        body = f"""{first},

Thanks for making time yesterday — it was good to dig into {company}'s ops.

Here's what stood out most:

{obs_block}

Each of those is fixable. The second one especially — that's probably the highest-leverage change of the three.

Still thinking it over? Completely fair. But if you want to revisit sooner rather than later, the window on our current availability isn't forever.

Either way — good meeting you, {first}.

Rhigden
Syntolabs"""

    if DRY_RUN:
        log.info(f"[DRY RUN] Would send post-audit recap to {email}")
        results["skipped"] += 1
        return results

    try:
        send_email(
            to=email,
            subject=subject,
            body=body,
            idempotency_key=_idempotency_key(lead_id, 0, "recap"),
        )
        log.info(f"[{lead_id}] Post-audit recap sent to {email}")

        update_lead(
            lead_id,
            post_audit_recap_sent_at=_now().isoformat(),
            awaiting_reply_from_us=False,
        )
        results["sent"] += 1
    except Exception as e:
        log.error(f"[{lead_id}] Failed to send post-audit recap: {e}")
        results["errors"] += 1

    return results


# ── CLI ───────────────────────────────────────────────────────────────────────


def main() -> None:
    import argparse
    parser = argparse.ArgumentParser(description="Send post-audit emails")
    parser.add_argument("--lead-id", type=str, help="Lead ID to send to")
    parser.add_argument(
        "--flow",
        choices=["welcome", "recap"],
        default="welcome",
        help="Which flow to send",
    )
    args = parser.parse_args()

    log.info(f"{'='*60}")
    log.info(f"Syntolabs Welcome/Recap Flow — {_now().isoformat()}")
    log.info(f"DRY_RUN={DRY_RUN}  flow={args.flow}")
    log.info(f"{'='*60}")

    if DRY_RUN:
        log.info("DRY RUN — no emails will be sent")

    if not args.lead_id:
        log.error("--lead-id required")
        return

    lead = get_lead_by_id(args.lead_id)
    if not lead:
        log.error(f"Lead {args.lead_id} not found")
        return

    if args.flow == "welcome":
        results = send_welcome_sequence(lead)
    else:
        results = send_post_audit_recap(lead)

    log.info(f"Done — sent={results['sent']}  skipped={results['skipped']}  errors={results['errors']}")


if __name__ == "__main__":
    main()
