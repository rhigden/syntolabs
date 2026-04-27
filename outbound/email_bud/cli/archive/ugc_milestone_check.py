#!/usr/bin/env python3
"""
ugc_milestone_check.py — Module 3 Step 1: Request Testimonials

Finds active clients who have hit a milestone and sends a testimonial request.
Run manually when Rhigden notices a client milestone.

Usage:
    python3 email_bud/cli/ugc_milestone_check.py                   # list active clients without testimonials
    python3 email_bud/cli/ugc_milestone_check.py --lead-id 42      # send request for specific lead
    python3 email_bud/cli/ugc_milestone_check.py --lead-id 42 --milestone first_result
    python3 email_bud/cli/ugc_milestone_check.py --dry-run         # preview without sending
"""

import argparse
import logging
import sys
from datetime import datetime
from pathlib import Path

# Ensure we use the project venv (handles direct absolute-path invocation)
_VENV_PY = Path(__file__).resolve().parent.parent.parent / ".venv" / "bin" / "python3"
if _VENV_PY.exists() and sys.executable != str(_VENV_PY):
    import subprocess

    result = subprocess.run([str(_VENV_PY), __file__] + sys.argv[1:])
    raise SystemExit(result.returncode)

# ── Env bootstrap ─────────────────────────────────────────────────────────────
import os

# Resolve __file__ to absolute FIRST (before any chdir), then compute both paths
_SCRIPT_FILE = Path(__file__).resolve()
ROOT = _SCRIPT_FILE.parent.parent  # email_bud/ dir = 2 levels up from script (for logs/data)
_PROJECT_ROOT = _SCRIPT_FILE.parent.parent.parent  # project root = 3 levels up
sys.path.insert(0, str(_PROJECT_ROOT))  # project root → email_bud package in sys.path
os.chdir(ROOT)  # chdir to email_bud/ for log paths relative to email_bud/data/

from dotenv import load_dotenv

load_dotenv()

from email_bud.data import get_all_leads, update_lead
from email_bud.send import send_email
from email_bud.shared.base import is_dry_run

# ── Logging ───────────────────────────────────────────────────────────────────
LOG_PATH = ROOT / "data" / "ugc_milestone_check.log"
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
    handlers=[
        logging.FileHandler(LOG_PATH),
        logging.StreamHandler(sys.stdout),
    ],
)
_log = logging.getLogger("ugc_milestone_check")

# ── Milestone types ───────────────────────────────────────────────────────────
MILESTONE_TYPES = {
    "1": ("first_result", "First result delivered"),
    "2": ("campaign_launch", "Campaign launch"),
    "3": ("campaign_end", "Campaign wrapped up"),
    "4": ("case_study", "Case study moment"),
    "5": ("nps_survey", "NPS / feedback survey"),
    "6": ("monthly_review", "Monthly review"),
}

MILESTONE_LABELS = {
    "first_result": "first result",
    "campaign_launch": "the launch of your campaign",
    "campaign_end": "wrapping up your campaign",
    "case_study": "the case study moment",
    "nps_survey": "your feedback survey",
    "monthly_review": "your monthly review",
}

# ── Active pipeline stages for UGC ──────────────────────────────────────────
ACTIVE_STAGES = {"sql", "opportunity", "closed won"}


def _active_without_testimonial() -> list[dict]:
    """Return active leads with no testimonial collected yet."""
    leads = get_all_leads()
    results = []
    for lead in leads:
        stage = (lead.get("pipeline_stage") or "").strip().lower()
        if stage not in ACTIVE_STAGES:
            continue
        status = lead.get("testimonial_status", "").strip().lower()
        if status and status not in ("none", ""):
            continue
        results.append(lead)
    return results


def _build_request_email(lead: dict, milestone_type: str) -> tuple[str, str]:
    """Build testimonial request subject + body for a lead."""
    first_name = (lead.get("name") or "there").split()[0]
    company = lead.get("company") or "your project"
    milestone_label = MILESTONE_LABELS.get(milestone_type, f"the milestone: {milestone_type}")

    subject = f"{company} — quick question"

    body = f"""{first_name},

Following up on {milestone_label}. Huge congrats if that's wrapped — those results look solid.

Quick favor: would you be open to a 2-sentence quote we could use (anonymously if preferred)? Something like:

"[Result you achieved] — [what it meant for the business]"

No ifs, no pressure. Completely up to you.

Rhigden"""
    return subject, body


def run(lead_id: str | None = None, milestone_type: str | None = None) -> dict:
    """
    Main entry point.

    Args:
        lead_id: If provided, process this lead specifically.
        milestone_type: e.g. "first_result". If None, prompt_interactive is skipped
                        and the caller is responsible for handling the selection.

    Returns:
        dict with counts: {leads_checked, requests_sent, skipped, errors}
    """
    dry = is_dry_run()
    _log.info(f"Starting UGC milestone check  (dry_run={dry})")

    if lead_id:
        leads = [l for l in get_all_leads() if str(l.get("id")) == str(lead_id)]
        if not leads:
            _log.error(f"Lead {lead_id} not found")
            return {"leads_checked": 0, "requests_sent": 0, "skipped": 0, "errors": 1}
        target = leads[0]
        leads_checked = 1
    else:
        target = None
        leads_checked = 0

    requests_sent = 0
    skipped = 0
    errors = 0
    today_iso = datetime.now().date().isoformat()

    # ── Interactive: pick milestone ────────────────────────────────────────────
    if milestone_type is None and target is not None:
        print("\nSelect milestone type:")
        for key, (val, label) in MILESTONE_TYPES.items():
            print(f"  {key}) {label}  ({val})")
        choice = input(f"\nMilestone [{'/'.join(MILESTONE_TYPES)}]: ").strip()
        milestone_type = MILESTONE_TYPES.get(choice, (None, None))[0]
        if milestone_type is None:
            print("Invalid selection — aborting.")
            return {"leads_checked": 0, "requests_sent": 0, "skipped": 1, "errors": 0}

    # ── Single-lead mode ──────────────────────────────────────────────────────
    if target is not None:
        lead_id_str = str(target.get("id"))
        company = target.get("company", "?")
        email = target.get("email", "")

        if not email:
            _log.warning(f"Lead {lead_id_str} ({company}) has no email — skipping")
            skipped += 1
            return {"leads_checked": 1, "requests_sent": 0, "skipped": skipped, "errors": 0}

        subject, body = _build_request_email(target, milestone_type)

        if dry:
            _log.info(f"[DRY RUN] Would send testimonial request to {email} | subject={subject}")
            print(f"\n[DRY RUN] Would send to: {email}")
            print(f"Subject: {subject}\n")
            print(body)
            print()
            skipped += 1
        else:
            try:
                idempotency_key = f"ugc-request-{lead_id_str}-{today_iso}"
                result = send_email(
                    to=email,
                    subject=subject,
                    body=body,
                    idempotency_key=idempotency_key,
                )
                _log.info(f"Sent testimonial request to {email} | id={result.get('id')}")
                update_lead(
                    lead_id_str,
                    testimonial_collected_at=today_iso,
                    testimonial_status="requested",
                    ugc_milestone_type=milestone_type,
                )
                requests_sent += 1
            except Exception as e:
                _log.error(f"Failed to send to {email}: {e}")
                errors += 1

        return {
            "leads_checked": leads_checked,
            "requests_sent": requests_sent,
            "skipped": skipped,
            "errors": errors,
        }

    # ── List mode (no lead-id) ─────────────────────────────────────────────────
    candidates = _active_without_testimonial()
    if not candidates:
        _log.info("No active clients without testimonials found.")
        print("\nNo active clients without testimonials found.")
        return {"leads_checked": 0, "requests_sent": 0, "skipped": 0, "errors": 0}

    print(f"\nActive clients without testimonials ({len(candidates)}):")
    print(f"{'ID':<6} {'Name':<25} {'Company':<30} {'Stage':<15}")
    print("-" * 80)
    for l in candidates:
        print(
            f"{l.get('id'):<6} {l.get('name', ''):<25} {l.get('company', ''):<30} "
            f"{l.get('pipeline_stage', ''):<15}"
        )

    print("\nRun with --lead-id <id> to send a testimonial request for a specific client.")
    return {"leads_checked": len(candidates), "requests_sent": 0, "skipped": 0, "errors": 0}


def main() -> None:
    parser = argparse.ArgumentParser(description="UGC milestone check — request testimonials")
    parser.add_argument("--lead-id", help="Specific lead ID to process")
    parser.add_argument("--milestone", help="Milestone type (e.g. first_result, campaign_launch)")
    parser.add_argument("--dry-run", action="store_true", help="Preview without sending")
    args = parser.parse_args()

    # Honour --dry-run flag directly (bypasses env var)
    if args.dry_run:
        os.environ["DRY_RUN"] = "true"

    result = run(lead_id=args.lead_id, milestone_type=args.milestone)
    print(f"\nSummary: {result}")


if __name__ == "__main__":
    main()
