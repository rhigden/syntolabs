#!/usr/bin/env python3
"""
ugc_collect.py — Module 3 Step 2: Collect and Format Testimonials

Handles a testimonial reply: fetches it from Resend, cleans it up,
saves to the proof library in standard format, updates the lead,
and creates a CRM review task.

Usage:
    python3 scripts/ugc_collect.py --lead-id 42
    python3 scripts/ugc_collect.py --lead-id 42 --dry-run
    python3 scripts/ugc_collect.py --check-replies        # scan for leads with replies but no testimonial
"""

import argparse
import logging
import re
import sys
from datetime import date, datetime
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

import resend
resend.api_key = os.getenv("RESEND_API_KEY", "")

from email_bud.data import get_all_leads, update_lead
from email_bud.send import send_email
from email_bud.crm_tasks import create_task
from email_bud.shared.base import is_dry_run

# ── Logging ───────────────────────────────────────────────────────────────────
LOG_PATH = ROOT / "data" / "ugc_collect.log"
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
    handlers=[
        logging.FileHandler(LOG_PATH),
        logging.StreamHandler(sys.stdout),
    ],
)
_log = logging.getLogger("ugc_collect")

# ── Proof library dir ─────────────────────────────────────────────────────────
PROOF_DIR = ROOT / "ops" / "proof-library" / "testimonials"

# ── Helpers ────────────────────────────────────────────────────────────────────

def _clean_testimonial(raw: str) -> str:
    """Strip email signatures and trailing filler from a testimonial reply."""
    # Remove signature block lines (lines starting with known signature patterns)
    lines = raw.strip().splitlines()
    cleaned = []
    skip_patterns = (
        re.compile(r"^[\s]*[-_~]{2,}[\s]*$"),           # --- or ___
        re.compile(r"^[\s]*(sent|written|on) (from|with|using|from) ", re.I),
        re.compile(r"^[\s]*get.*syntolabs", re.I),
        re.compile(r"^[\s]*www\.", re.I),
        re.compile(r"^[\s]*http"),
        re.compile(r"^[\s]*\(he/him|she/her|they/them\)", re.I),
        re.compile(r"^[\s]*^[a-z]+ @", re.I),             # email addresses
    )
    for line in lines:
        if any(p.match(line.strip()) for p in skip_patterns):
            break
        cleaned.append(line)
    body = "\n".join(cleaned).strip()
    # Collapse multiple blank lines
    body = re.sub(r"\n{3,}", "\n\n", body)
    return body.strip()


def _extract_core_quote(cleaned: str) -> str:
    """Pull the best 1-3 sentences as the formatted testimonial."""
    # Split on sentence-ending punctuation, filter very short fragments
    sentences = re.split(r"(?<=[.!?])\s+", cleaned)
    meaningful = [s.strip() for s in sentences if len(s.strip()) > 15]
    # Return up to 3 sentences
    return " ".join(meaningful[:3])


def _build_proof_line(cleaned: str) -> str:
    """Create a short proof line from the testimonial."""
    # Try to find a metric or result phrase
    result_match = re.search(
        r"([\w\s]+?)\s+(?:up|in|by|to|from)\s+[\w\s\d]+(?:%|percent)?(?:\s+[^\.]{3,30})?",
        cleaned, re.I
    )
    if result_match:
        snippet = cleaned[result_match.start():result_match.start() + 80]
        return f'"{snippet.strip().rstrip(",.;")}"'
    # Fall back: first 60 chars as a quote
    return f'"{cleaned[:80].strip().rstrip(",.;")}..."'


def _fetch_reply_body(message_id: str) -> str:
    """Fetch raw email body from Resend API given a message ID."""
    try:
        from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError
        with ThreadPoolExecutor(max_workers=1) as executor:
            future = executor.submit(resend.Emails.get, message_id)
            try:
                msg = future.result(timeout=15)
            except FuturesTimeoutError:
                _log.warning(f"Resend API timed out fetching message {message_id}")
                return ""
        # Resend returns the email object; body is in text or html field
        return msg.get("text", "") or msg.get("html", "")
    except Exception as e:
        _log.warning(f"Could not fetch message {message_id}: {e}")
        return ""


def _format_testimonial(
    company: str,
    milestone_type: str,
    raw: str,
    cleaned: str,
    formatted: str,
    proof_line: str,
) -> str:
    today = date.today().isoformat()
    return f"""## Testimonial — {company}

Date: {today}
Milestone: {milestone_type}
Status: received

### Raw Quote
{raw}

### Formatted (2-3 sentences)
{formatted}

### Proof Line (metric + result)
{proof_line}

### Use Cases
- LinkedIn post: {formatted[:200]}
- Proposal proof point: {proof_line}
- Email signature: {proof_line}
"""


def run(lead_id: str | None = None, check_replies: bool = False) -> dict:
    """
    Args:
        lead_id: Specific lead to process.
        check_replies: Scan for leads with replies but no collected testimonial.

    Returns:
        dict with counts: {processed, skipped, errors}
    """
    dry = is_dry_run()
    _log.info(f"Starting UGC collect  (dry_run={dry})")

    processed = 0
    skipped    = 0
    errors     = 0

    # ── Find leads to process ─────────────────────────────────────────────────
    if lead_id:
        leads = [l for l in get_all_leads() if str(l.get("id")) == str(lead_id)]
        if not leads:
            _log.error(f"Lead {lead_id} not found")
            return {"processed": 0, "skipped": 0, "errors": 1}
    elif check_replies:
        leads = []
        for l in get_all_leads():
            if l.get("testimonial_status") in ("requested", "received"):
                continue
            reply_id = l.get("last_reply_email_id", "").strip()
            if not reply_id:
                continue
            # Has a reply but no testimonial collected
            leads.append(l)
        if not leads:
            _log.info("No leads with replies pending testimonial collection.")
            print("No leads with replies pending testimonial collection.")
            return {"processed": 0, "skipped": 0, "errors": 0}
        print(f"\nFound {len(leads)} lead(s) with replies pending testimonial collection:")
        for l in leads:
            print(f"  [{l.get('id')}] {l.get('name')} <{l.get('email')}> — "
                  f"reply at {l.get('last_reply_email_id')}")
    else:
        _log.info("Specify --lead-id or --check-replies.")
        return {"processed": 0, "skipped": 0, "errors": 0}

    # ── Process each lead ─────────────────────────────────────────────────────
    for lead in leads:
        lid       = str(lead.get("id"))
        company   = lead.get("company", "Unknown")
        email     = lead.get("email", "")
        milestone = lead.get("ugc_milestone_type") or "first_result"
        reply_id  = lead.get("last_reply_email_id", "").strip()

        # Fetch reply body
        raw_body = ""
        if reply_id:
            raw_body = _fetch_reply_body(reply_id)
        else:
            _log.warning(f"No last_reply_email_id for lead {lid} — cannot collect.")
            errors += 1
            continue

        if not raw_body:
            _log.warning(f"Empty reply body for lead {lid} — skipping.")
            errors += 1
            continue

        cleaned   = _clean_testimonial(raw_body)
        formatted = _extract_core_quote(cleaned)
        proof     = _build_proof_line(cleaned)

        today_iso = date.today().isoformat()
        filename  = f"{company.lower().replace(' ', '-')}-{today_iso}.md"
        out_path  = PROOF_DIR / filename

        if dry:
            _log.info(f"[DRY RUN] Would save testimonial to {out_path}")
            print(f"\n[DRY RUN] Would save to: {out_path}")
            print(f"--- Formatted testimonial ---\n{formatted}\n--- Proof line ---\n{proof}")
            skipped += 1
            continue

        # Save to proof library
        try:
            out_path.parent.mkdir(parents=True, exist_ok=True)
            content = _format_testimonial(company, milestone, raw_body, cleaned, formatted, proof)
            out_path.write_text(content)
            _log.info(f"Saved testimonial to {out_path}")
        except Exception as e:
            _log.error(f"Failed to write {out_path}: {e}")
            errors += 1
            continue

        # Update lead
        try:
            update_lead(
                lid,
                testimonial_status="received",
                testimonial_text=formatted,
            )
            _log.info(f"Updated lead {lid}: testimonial_status=received")
        except Exception as e:
            _log.error(f"Failed to update lead {lid}: {e}")
            errors += 1

        # Create CRM review task
        try:
            create_task(
                task_type="FOLLOW_UP",
                lead_id=lid,
                email=email,
                name=lead.get("name"),
                company=company,
                note=(
                    f"Testimonial received — needs review and approval.\n"
                    f"File: {out_path.name}\n"
                    f"Milestone: {milestone}\n"
                    f"Formatted: {formatted[:100]}..."
                ),
            )
            _log.info(f"Created CRM review task for lead {lid}")
        except Exception as e:
            _log.warning(f"Failed to create CRM task for lead {lid}: {e}")

        processed += 1

    return {"processed": processed, "skipped": skipped, "errors": errors}


def main() -> None:
    parser = argparse.ArgumentParser(description="UGC collect — format and file testimonial replies")
    parser.add_argument("--lead-id",       help="Specific lead ID to process")
    parser.add_argument("--check-replies", action="store_true",
                        help="Scan for leads with replies but no testimonial")
    parser.add_argument("--dry-run",       action="store_true", help="Preview without writing")
    args = parser.parse_args()

    if args.dry_run:
        os.environ["DRY_RUN"] = "true"

    result = run(lead_id=args.lead_id, check_replies=args.check_replies)
    print(f"\nSummary: {result}")


if __name__ == "__main__":
    main()
