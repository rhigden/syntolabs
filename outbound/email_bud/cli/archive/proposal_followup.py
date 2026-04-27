#!/usr/bin/env python3
"""
proposal_followup.py — Post-proposal follow-up sequence.

Usage:
    python3 scripts/proposal_followup.py --lead-id 123
    python3 scripts/proposal_followup.py --lead-id 123 --step 2
    python3 scripts/proposal_followup.py --dry-run

Follow-up cadence (if no reply):
    Day 2:  "Following up on the proposal" — short check-in
    Day 5:  "Questions on the proposal" — address likely objections
    Day 10: "Last thoughts" — final email, close cleanly if no reply

For each follow-up:
    1. Check if proposal was already sent for this lead
    2. Check if we've already sent N follow-ups (max 3)
    3. Send the next follow-up in the sequence
    4. Update lead: last_followup_sent_at, followup_count++
    5. After day 10 follow-up: create CRM task "Proposal closed — follow up in 90 days" with type STALE_FOLLOW_UP
"""

from __future__ import annotations

import argparse
import logging
import re
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

from dotenv import load_dotenv
load_dotenv(Path(__file__).parent.parent.parent / ".env")

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from email_bud.shared.base import is_dry_run
from email_bud.send import send_email
from email_bud.data import get_lead_by_id, update_lead
from email_bud.crm_tasks import create_task
from email_bud.shared.pii import mask_email

_log = logging.getLogger(__name__)

LOG_FILE = Path(__file__).parent.parent / "data" / "proposal_send.log"
REPO_ROOT = Path(__file__).parent.parent

# ── Follow-up templates ────────────────────────────────────────────────────────

FOLLOWUP_TEMPLATES = {
    1: {
        "day": 2,
        "subject": "Re: Proposal for {company}",
        "body_fn": lambda lead, company, first: (
            f"Hey {first},\n\n"
            f"Wanted to make sure this landed. Happy to walk you through anything that "
            f"doesn't quite fit — or adjust anything that doesn't feel right for where you're at.\n\n"
            f"Rhigden"
        ),
    },
    2: {
        "day": 5,
        "subject": "{company} proposal — one thought",
        "body_fn": lambda lead, company, first: (
            f"Hey {first},\n\n"
            f"One thing I'd add to what we sent: the biggest thing agency founders tell me "
            f"after we build this is that they wish they'd started sooner.\n\n"
            f"Worth a quick conversation if the timing's close.\n\n"
            f"Rhigden"
        ),
    },
    3: {
        "day": 10,
        "subject": "Last one from me on this",
        "body_fn": lambda lead, company, first: (
            f"Hey {first},\n\n"
            f"I've sent a few notes on the proposal. I'll leave it here — "
            f"if it ever makes sense to revisit, I'm around.\n\n"
            f"Best,\n"
            f"Rhigden"
        ),
    },
}


# ── Helpers ───────────────────────────────────────────────────────────────────

def _get_followup_count(lead: dict) -> int:
    """Get number of follow-ups already sent."""
    return int(lead.get("followup_count") or 0)


def _get_last_followup_sent(lead: dict) -> str | None:
    """Get ISO timestamp of last follow-up."""
    return lead.get("last_followup_sent_at")


def _days_since(timestamp: str | None) -> int | None:
    """Return days since a timestamp, or None if invalid."""
    if not timestamp:
        return None
    try:
        dt = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
        delta = datetime.now(timezone.utc) - dt
        return delta.days
    except (ValueError, TypeError):
        return None


def _get_first_name(name: str | None) -> str:
    """Extract first name from full name."""
    if not name:
        return "there"
    return name.strip().split()[0]


def _can_follow_up(lead: dict, step: int) -> tuple[bool, str]:
    """Check if follow-up step is appropriate for this lead.

    Returns (can_send, reason).
    """
    # Proposal must have been sent
    proposal_sent = lead.get("proposal_sent_at")
    if not proposal_sent:
        return False, "No proposal sent for this lead"

    # Check follow-up count
    count = _get_followup_count(lead)
    max_followups = 3

    if count >= max_followups:
        return False, f"Max follow-ups ({max_followups}) already sent"

    # Check we haven't jumped ahead — must send steps in order
    if step != count + 1:
        next_step = count + 1
        return False, f"Next follow-up should be step {next_step}, not {step}"

    # Check minimum day gap
    last_sent = _get_last_followup_sent(lead)
    if last_sent:
        days_since = _days_since(last_sent)
        template = FOLLOWUP_TEMPLATES.get(step, {})
        min_days = template.get("day", 2)
        if days_since is not None and days_since < min_days:
            return False, f"Step {step} requires {min_days} days since last follow-up, only {days_since} passed"

    return True, "OK"


def _get_reply_signal(lead: dict) -> str | None:
    """Check if the lead has replied to any email since proposal was sent."""
    last_reply = lead.get("last_reply_at")
    proposal_sent = lead.get("proposal_sent_at")
    if last_reply and proposal_sent:
        try:
            reply_dt = datetime.fromisoformat(last_reply.replace("Z", "+00:00"))
            sent_dt = datetime.fromisoformat(proposal_sent.replace("Z", "+00:00"))
            if reply_dt > sent_dt:
                return last_reply
        except (ValueError, TypeError):
            pass
    return None


# ── Follow-up sender ────────────────────────────────────────────────────────────

def send_followup(
    lead_id: str,
    step: int | None = None,
    dry_run: bool | None = None,
) -> dict:
    """Send the next follow-up email for a proposal."""
    lead = get_lead_by_id(lead_id)
    if not lead:
        return {"status": "error", "message": f"Lead {lead_id} not found"}

    email = lead.get("email", "")
    name = lead.get("name") or ""
    company = lead.get("company") or "your company"
    first = _get_first_name(name)

    # Check if they've replied — if so, don't send follow-up
    if _get_reply_signal(lead):
        _log.info(f"[PROPOSAL FOLLOWUP] Lead {lead_id} has replied — skipping follow-up")
        return {
            "status": "skipped",
            "reason": "Lead has replied since proposal was sent",
            "lead_id": lead_id,
        }

    # Determine next step
    current_count = _get_followup_count(lead)
    if step is None:
        step = current_count + 1

    if step > 3:
        _log.info(f"[PROPOSAL FOLLOWUP] All follow-ups exhausted for lead {lead_id}")
        return {
            "status": "done",
            "reason": "All 3 follow-ups sent",
            "lead_id": lead_id,
        }

    # Check if we can send this step
    can_send, reason = _can_follow_up(lead, step)
    if not can_send:
        return {"status": "skipped", "reason": reason, "lead_id": lead_id, "step": step}

    template = FOLLOWUP_TEMPLATES[step]
    subject = template["subject"].format(company=company)
    body = template["body_fn"](lead, company, first)

    _log.info(
        f"[PROPOSAL FOLLOWUP] Sending step {step} to {email} subject='{subject}'"
    )

    if is_dry_run() if dry_run is None else dry_run:
        _log.info(f"[DRY RUN] Would send follow-up step {step} to {mask_email(email)}")
        return {
            "status": "dry_run",
            "step": step,
            "to": email,
            "subject": subject,
            "lead_id": lead_id,
            "reason": "Dry run",
        }

    # Send the email
    idempotency_key = (
        f"proposal-followup-{lead_id}-step{step}-"
        f"{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"
    )
    try:
        result = send_email(
            to=email,
            subject=subject,
            body=body,
            idempotency_key=idempotency_key,
        )
    except Exception as e:
        _log.error(f"[PROPOSAL FOLLOWUP] Send failed: {e}")
        return {"status": "error", "message": str(e), "lead_id": lead_id}

    # Update lead
    now = datetime.now(timezone.utc).isoformat()
    update_lead(
        lead_id,
        last_followup_sent_at=now,
        followup_count=str(current_count + 1),
    )
    _log.info(
        f"[PROPOSAL FOLLOWUP] Updated lead={lead_id} "
        f"followup_count={current_count + 1} last_followup_sent_at={now}"
    )

    # After step 3, create stale follow-up task for 90 days out
    if step == 3:
        stale_note = (
            f"Proposal closed — all follow-ups sent. "
            f"Re-engage in 90 days if lead still in market."
        )
        create_task(
            task_type="STALE_FOLLOW_UP",
            lead_id=lead_id,
            email=email,
            name=name,
            company=company,
            note=stale_note,
        )
        _log.info(f"[PROPOSAL FOLLOWUP] Created STALE_FOLLOW_UP task for lead={lead_id}")
        # Close the lead in pipeline
        update_lead(
            lead_id,
            pipeline_stage="closed_lost",
            loss_reason="no_response_after_followup",
            closed_lost_at=now,
        )
        _log.info(f"[PROPOSAL FOLLOWUP] Marked lead={lead_id} as closed_lost")

    return {
        "status": "sent",
        "step": step,
        "to": email,
        "subject": subject,
        "lead_id": lead_id,
        "followup_count": current_count + 1,
        "resend_id": result.get("id") if isinstance(result, dict) else None,
    }


def process_all_pending(dry_run: bool | None = None) -> dict:
    """Process pending follow-ups for all leads with proposals sent.

    Finds all leads with pipeline_stage=Proposal, no reply since proposal,
    and followup_count < 3, and sends the next appropriate follow-up.
    """
    from email_bud.data import get_all_leads

    stats = {"processed": 0, "sent": 0, "skipped": 0, "errors": 0}
    now = datetime.now(timezone.utc)

    for lead in get_all_leads():
        if lead.get("pipeline_stage") != "Proposal":
            continue
        proposal_sent = lead.get("proposal_sent_at")
        if not proposal_sent:
            continue
        # Check if they replied
        if _get_reply_signal(lead):
            continue

        lead_id = str(lead.get("id"))
        count = _get_followup_count(lead)
        if count >= 3:
            continue

        # Check day gaps
        last_sent = _get_last_followup_sent(lead)
        next_step = count + 1
        min_days = FOLLOWUP_TEMPLATES.get(next_step, {}).get("day", 2)

        if last_sent:
            days_since = _days_since(last_sent)
            if days_since is not None and days_since < min_days:
                continue
        else:
            # Never followed up — check days since proposal
            days_since_proposal = _days_since(proposal_sent)
            if days_since_proposal is not None and days_since_proposal < min_days:
                continue

        stats["processed"] += 1
        result = send_followup(lead_id, step=next_step, dry_run=dry_run)
        if result.get("status") in ("sent", "dry_run"):
            stats["sent"] += 1
        elif result.get("status") == "skipped":
            stats["skipped"] += 1
        else:
            stats["errors"] += 1

    return stats


# ── CLI ───────────────────────────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(description="Send post-proposal follow-up emails")
    parser.add_argument("--lead-id", type=int, help="Lead ID to follow up on")
    parser.add_argument("--step", type=int, choices=[1, 2, 3], help="Follow-up step to send (1, 2, or 3)")
    parser.add_argument("--dry-run", action="store_true", default=None)
    parser.add_argument("--process-all", action="store_true", help="Process all pending follow-ups")
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        handlers=[logging.FileHandler(LOG_FILE)],
    )

    import os
    if args.dry_run is not None:
        os.environ["DRY_RUN"] = "true" if args.dry_run else "false"

    if args.process_all:
        result = process_all_pending(dry_run=args.dry_run)
        print(json.dumps(result, indent=2))
        return

    if not args.lead_id:
        parser.error("--lead-id or --process-all required")
        return

    result = send_followup(str(args.lead_id), step=args.step, dry_run=args.dry_run)
    print(json.dumps(result, indent=2, default=str))

    if result.get("status") == "error":
        sys.exit(1)


if __name__ == "__main__":
    import json
    main()
