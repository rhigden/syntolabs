#!/usr/bin/env python3
"""
send_drip.py — Syntolabs Outbound Drip Sender

Finds leads due for their next sequence step and sends via Resend.
Sends max 100 emails/day, geo-optimized to recipient's timezone.

Optimal windows (recipient local time):
  - Tue–Thu, 8–10am
  - Tue–Thu, 3–5pm

Daily cap resets at midnight UTC each day.

Usage:
    python3 scripts/send_drip.py
    DRY_RUN=true python3 scripts/send_drip.py   # preview mode
    DRY_RUN=false python3 scripts/send_drip.py  # live send
"""

from __future__ import annotations

from email_bud.fcntl_compat import flock, LOCK_SH, LOCK_EX, LOCK_NB, LOCK_UN
import json
import logging
import os
import signal
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

# Ensure we use the project venv
_VENV_PY = Path(__file__).resolve().parent.parent.parent / ".venv" / "bin" / "python3"
if _VENV_PY.exists() and sys.executable != str(_VENV_PY):
    import subprocess

    result = subprocess.run([str(_VENV_PY), __file__] + sys.argv[1:])
    raise SystemExit(result.returncode)

from dotenv import load_dotenv

load_dotenv(Path(__file__).parent.parent.parent / ".env")

import requests

_root = str(Path(__file__).parent.parent.parent)
if _root not in sys.path:
    sys.path.insert(0, _root)

from email_bud.data import get_all_leads, is_lead_due, update_lead
from email_bud.send import send_email
from email_bud.templates import build_email, get_idempotency_key
from email_bud.shared.base import is_dry_run

DRY_RUN = is_dry_run()

# File logging
DATA_DIR = Path(__file__).parent.parent / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)
_file_handler = logging.FileHandler(DATA_DIR / "send_drip.log", encoding="utf-8")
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

# ── Config ────────────────────────────────────────────────────────────────────

DAILY_CAP = 100
DOMAIN_START_DATE = os.getenv("DOMAIN_START_DATE", "2026-04-01")  # YYYY-MM-DD format
MAX_PER_RUN = 50
OPTIMAL_WINDOWS = [(8, 10), (15, 17)]
SEND_DAYS = (2, 3, 4)  # Tue, Wed, Thu (isoweekday: 1=Mon..7=Sun)

RESEND_API_KEY = os.getenv("RESEND_API_KEY", "")
ALERT_EMAIL = os.getenv("ALERT_EMAIL", "rhigden@syntolabs.xyz")
CAL_BOOKING_URL = os.getenv(
    "CAL_BOOKING_URL", "https://cal.com/rhigden-sonam-sherpa/discovery-call"
)

DAILY_COUNTER_FILE = DATA_DIR / "daily_sends.json"
CAP_ALERT_SENT_FILE = DATA_DIR / "cap_alert_sent.txt"

_session = requests.Session()
_session.headers.update({"Authorization": f"Bearer {RESEND_API_KEY}"} if RESEND_API_KEY else {})


# ── Cap Exhaustion Alert ─────────────────────────────────────────────────────

# Graceful shutdown support
_shutdown_requested = False


def _handle_shutdown(signum, frame):
    """Set shutdown flag on SIGTERM/SIGINT for clean batch exit."""
    global _shutdown_requested
    _shutdown_requested = True


signal.signal(signal.SIGTERM, _handle_shutdown)
signal.signal(signal.SIGINT, _handle_shutdown)


def _send_cap_alert(sent: int) -> None:
    """Send an alert when the daily email cap is reached."""
    if not ALERT_EMAIL:
        return

    # Check if we already sent an alert today
    today = datetime.now().strftime("%Y-%m-%d")
    alert_file = CAP_ALERT_SENT_FILE
    if alert_file.exists():
        last_sent = alert_file.read_text().strip()
        if last_sent == today:
            return  # already alerted today

    cap = get_daily_cap()
    body = f"""Daily email cap reached.

Sent: {sent}/{cap} emails today.
Remaining {cap - sent} quota unused.

Next window: tomorrow (if it's Tue–Thu) or next send day.

Leads past their optimal window will be picked up when the next send window opens.

— Syntolabs Auto-Sender"""

    try:
        send_email(
            to=ALERT_EMAIL,
            subject=f"📬 Daily cap reached: {sent}/{get_daily_cap()} emails sent",
            body=body,
            idempotency_key=f"cap-alert-{today}",
        )
        alert_file.write_text(today)
        log.info(f"Cap exhaustion alert sent to {ALERT_EMAIL}")
    except Exception as e:
        log.warning(f"Failed to send cap alert: {e}")


def _get_warmup_cap() -> int:
    """Compute daily cap based on domain age for warm-up progression.

    Week 1-2: 20/day
    Week 3-4: 40/day
    Week 5+:  75/day
    Absolute max: 100/day (set via DAILY_CAP)
    """
    try:
        start = datetime.strptime(DOMAIN_START_DATE, "%Y-%m-%d")
        days_old = (datetime.now() - start).days
    except (ValueError, TypeError):
        return DAILY_CAP

    if days_old < 14:
        return min(20, DAILY_CAP)
    elif days_old < 28:
        return min(40, DAILY_CAP)
    elif days_old < 35:
        return min(75, DAILY_CAP)
    else:
        return DAILY_CAP


def get_daily_cap() -> int:
    """Return effective daily cap — respects warm-up progression."""
    return _get_warmup_cap()


# ── Timezone Detection ───────────────────────────────────────────────────────

TLD_TZ = {
    "com": "America/New_York",
    "net": "America/New_York",
    "org": "America/New_York",
    "edu": "America/New_York",
    "gov": "America/New_York",
    "us": "America/New_York",
    "ca": "America/Toronto",
    "mx": "America/Mexico_City",
    "uk": "Europe/London",
    "co.uk": "Europe/London",
    "io": "Europe/London",
    "ac.uk": "Europe/London",
    "de": "Europe/Berlin",
    "fr": "Europe/Paris",
    "nl": "Europe/Amsterdam",
    "it": "Europe/Rome",
    "es": "Europe/Madrid",
    "pl": "Europe/Warsaw",
    "se": "Europe/Stockholm",
    "no": "Europe/Oslo",
    "dk": "Europe/Copenhagen",
    "fi": "Europe/Helsinki",
    "ie": "Europe/Dublin",
    "at": "Europe/Vienna",
    "ch": "Europe/Zurich",
    "be": "Europe/Brussels",
    "com.au": "Australia/Sydney",
    "net.au": "Australia/Sydney",
    "org.au": "Australia/Sydney",
    "edu.au": "Australia/Sydney",
    "co.nz": "Pacific/Auckland",
    "net.nz": "Pacific/Auckland",
    "in": "Asia/Kolkata",
    "co.in": "Asia/Kolkata",
    "sg": "Asia/Singapore",
    "com.sg": "Asia/Singapore",
    "hk": "Asia/Hong_Kong",
    "jp": "Asia/Tokyo",
    "co.jp": "Asia/Tokyo",
    "cn": "Asia/Shanghai",
    "com.cn": "Asia/Shanghai",
    "br": "America/Sao_Paulo",
    "com.br": "America/Sao_Paulo",
    "ar": "America/Argentina/Buenos_Aires",
    "cl": "America/Santiago",
    "co": "America/Bogota",
    "ae": "Asia/Dubai",
    "com.ae": "Asia/Dubai",
    "il": "Asia/Jerusalem",
    "za": "Africa/Johannesburg",
    "eg": "Africa/Cairo",
}

US_KNOWN = {"gmail", "yahoo", "hotmail", "outlook", "icloud", "aol", "protonmail", "mail"}


def infer_timezone(lead: dict[str, Any]) -> str:
    # Use enriched timezone field if present
    tz = lead.get("timezone", "").strip()
    if tz and tz not in ("None", "", None):
        return tz

    location = lead.get("location", "").strip().lower()
    if location:
        tz_map = {
            "new york": "America/New_York",
            "los angeles": "America/Los_Angeles",
            "chicago": "America/Chicago",
            "houston": "America/Chicago",
            "phoenix": "America/Phoenix",
            "denver": "America/Denver",
            "seattle": "America/Los_Angeles",
            "boston": "America/New_York",
            "miami": "America/New_York",
            "atlanta": "America/New_York",
            "toronto": "America/Toronto",
            "vancouver": "America/Vancouver",
            "montreal": "America/Toronto",
            "london": "Europe/London",
            "uk": "Europe/London",
            "england": "Europe/London",
            "germany": "Europe/Berlin",
            "berlin": "Europe/Berlin",
            "france": "Europe/Paris",
            "paris": "Europe/Paris",
            "netherlands": "Europe/Amsterdam",
            "amsterdam": "Europe/Amsterdam",
            "australia": "Australia/Sydney",
            "sydney": "Australia/Sydney",
            "melbourne": "Australia/Sydney",
            "new zealand": "Pacific/Auckland",
            "india": "Asia/Kolkata",
            "mumbai": "Asia/Kolkata",
            "delhi": "Asia/Kolkata",
            "singapore": "Asia/Singapore",
            "japan": "Asia/Tokyo",
            "brazil": "America/Sao_Paulo",
            "sao paulo": "America/Sao_Paulo",
        }
        for key, tz in tz_map.items():
            if key in location:
                return tz

    email = lead.get("email", "").strip().lower()
    if "@" in email:
        domain = email.split("@")[1]
        parts = domain.split(".")
        if len(parts) >= 2:
            tld_2 = f"{parts[-2]}.{parts[-1]}"
            if tld_2 in TLD_TZ:
                return TLD_TZ[tld_2]
        tld = parts[-1] if parts else ""
        if tld in TLD_TZ:
            return TLD_TZ[tld]
        local = parts[0] if parts else ""
        if local in US_KNOWN:
            return "America/New_York"

    return "America/New_York"


def get_local_hour(tz: str) -> tuple[int, int]:
    """Get local hour and weekday for a timezone, DST-aware.

    Uses zoneinfo for proper DST handling instead of hardcoded offsets.
    Falls back to America/New_York if the timezone is invalid.
    """
    from zoneinfo import ZoneInfo

    try:
        tz_info = ZoneInfo(tz)
    except (KeyError, Exception):
        tz_info = ZoneInfo("America/New_York")
    local = datetime.now(tz_info)
    return local.hour, local.isoweekday()


def is_optimal_window(tz: str) -> bool:
    hour, weekday = get_local_hour(tz)
    if weekday not in SEND_DAYS:
        return False
    for start, end in OPTIMAL_WINDOWS:
        if start <= hour < end:
            return True
    return False


def next_optimal_window(tz: str) -> str:
    hour, weekday = get_local_hour(tz)
    day_names = {1: "Tue", 2: "Wed", 3: "Thu", 4: "Fri", 5: "Sat", 6: "Sat", 7: "Sun"}
    for start, end in OPTIMAL_WINDOWS:
        if start <= hour < end:
            return f"now (until {end:02d}:00 local)"
    if weekday in SEND_DAYS and hour < 10:
        return f"today {10:02d}:00–{17:02d}:00 local"
    for i in range(1, 8):
        check_day = ((weekday - 1 + i) % 7) + 1
        if check_day in SEND_DAYS:
            day_name = day_names.get(((weekday - 1 + i) % 7) + 1, "next send day")
            return f"{day_name} 08:00–10:00 local"
    return "next send day"


# ── Daily Cap ─────────────────────────────────────────────────────────────────


def _load_counter() -> dict:
    """Load counter with exclusive lock — safe for concurrent reads/writes."""
    if not DAILY_COUNTER_FILE.exists():
        return {"date": "", "sent": 0, "by_tz": {}}
    try:
        fd = os.open(str(DAILY_COUNTER_FILE), os.O_RDWR)
        flock(fd, LOCK_EX)
        try:
            data = json.loads(os.read(fd, 8192).decode("utf-8"))
        finally:
            flock(fd, LOCK_UN)
            os.close(fd)
    except Exception as _exc:
        log.warning("Error (returning fallback): %s", _exc)
        return {"date": "", "sent": 0, "by_tz": {}}
    today = datetime.now().strftime("%Y-%m-%d")
    if data.get("date") != today:
        return {"date": today, "sent": 0, "by_tz": {}}
    return data


def _save_counter(data: dict) -> None:
    """Save counter atomically: write to temp file, rename under exclusive lock."""
    DAILY_COUNTER_FILE.parent.mkdir(parents=True, exist_ok=True)
    # Write to temp file first, then rename (atomic)
    tmp_fd, tmp_path = tempfile.mkstemp(dir=DAILY_COUNTER_FILE.parent, suffix=".json")
    try:
        os.write(tmp_fd, json.dumps(data, indent=2).encode("utf-8"))
        os.fsync(tmp_fd)
        os.close(tmp_fd)
        # Atomically replace counter file
        fd = os.open(str(DAILY_COUNTER_FILE), os.O_RDWR | os.O_CREAT, 0o644)
        flock(fd, LOCK_EX)
        try:
            os.rename(tmp_path, DAILY_COUNTER_FILE)
        finally:
            flock(fd, LOCK_UN)
            os.close(fd)
    except Exception:
        os.close(tmp_fd)
        if os.path.exists(tmp_path):
            os.unlink(tmp_path)
        raise


def check_and_increment(counter: dict, tz: str) -> tuple[bool, dict]:
    """Atomically check cap and increment counter. Returns (allowed, updated_counter)."""
    today = datetime.now().strftime("%Y-%m-%d")
    DAILY_COUNTER_FILE.parent.mkdir(parents=True, exist_ok=True)

    fd = os.open(str(DAILY_COUNTER_FILE), os.O_RDWR | os.O_CREAT, 0o644)
    flock(fd, LOCK_EX)
    try:
        try:
            data = json.loads(os.read(fd, 8192).decode("utf-8"))
        except (json.JSONDecodeError, OSError):
            data = {"date": "", "sent": 0, "by_tz": {}}

        if data.get("date") != today:
            data = {"date": today, "sent": 0, "by_tz": {}}

        if data["sent"] >= get_daily_cap():
            return False, data

        data["sent"] += 1
        data["by_tz"][tz] = data["by_tz"].get(tz, 0) + 1

        os.ftruncate(fd, 0)
        os.lseek(fd, 0, os.SEEK_SET)
        os.write(fd, json.dumps(data, indent=2).encode("utf-8"))
        os.fsync(fd)
        return True, data
    finally:
        flock(fd, LOCK_UN)
        os.close(fd)


def _rollback_increment(tz: str) -> None:
    """Decrement the counter (used when a send fails after incrementing)."""
    DAILY_COUNTER_FILE.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(str(DAILY_COUNTER_FILE), os.O_RDWR | os.O_CREAT, 0o644)
    flock(fd, LOCK_EX)
    try:
        try:
            data = json.loads(os.read(fd, 8192).decode("utf-8"))
        except (json.JSONDecodeError, OSError):
            return
        data["sent"] = max(0, data.get("sent", 1) - 1)
        data["by_tz"][tz] = max(0, data.get("by_tz", {}).get(tz, 1) - 1)
        os.ftruncate(fd, 0)
        os.lseek(fd, 0, os.SEEK_SET)
        os.write(fd, json.dumps(data, indent=2).encode("utf-8"))
        os.fsync(fd)
    finally:
        flock(fd, LOCK_UN)
        os.close(fd)


# ── Lead Helpers ──────────────────────────────────────────────────────────────


FIT_SCORE_MIN = 30  # minimum fit score for outbound (must match context/rules.md)


def _get_due_leads(
    leads: list[dict[str, Any]],
    max_results: int = 200,
    force_email: str | None = None,
) -> list[dict[str, Any]]:
    from email_bud.data import get_suppressed_emails, calculate_fit_score

    suppressed = get_suppressed_emails()
    due = []
    for lead in leads:
        email = lead.get("email", "")
        status = lead.get("status", "").strip().lower()
        enriched = lead.get("enriched_success", "").strip().lower()
        loss_reason = lead.get("loss_reason", "").strip().lower()
        is_force = force_email is not None and email.strip().lower() == force_email.strip().lower()

        if not email:
            continue
        # Skip: bad status or closed-lost pipeline
        if status not in ("new", "sent"):
            continue
        if lead.get("pipeline_stage", "").strip().lower() == "closed_lost":
            continue
        # Skip: no enrichment
        if enriched != "true":
            continue
        # Skip: suppressed or bounced/complained
        if email.lower() in suppressed:
            continue
        # Skip: explicitly said not interested (loss_reason = suppression signal)
        if loss_reason in ("not_interested", "wrong_person", "bad_data"):
            continue
        # Fit score gate — skip low-quality prospects before they enter the sequence
        fit_score = calculate_fit_score(lead)
        if fit_score < FIT_SCORE_MIN:
            continue
        # Pipeline Coordination Gate — allow lead/mql/sql through (closed_lost filtered above)
        pipeline_stage = lead.get("pipeline_stage", "").strip().lower()
        if pipeline_stage and pipeline_stage not in ("lead", "mql", "sql"):
            continue
        # Due check — bypassed only for the exact force-send email
        is_force = force_email is not None and email.strip().lower() == force_email.strip().lower()
        if is_force:
            is_due, next_step = True, 1
        else:
            is_due, next_step = is_lead_due(lead)
        if not is_due or next_step == 0:
            continue
        # Don't interrupt existing conversation (only applies to normal sends, not force)
        if not is_force and lead.get("awaiting_reply_from_us", "").strip().lower() == "true":
            continue

        lead = dict(lead)
        lead["next_step"] = next_step
        lead["fit_score"] = fit_score
        if is_force:
            lead["fit_score"] = 99999  # Push to top of sort order
        due.append(lead)

    # Sort by fit_score desc — highest-fit prospects get sent first
    due.sort(key=lambda l: l.get("fit_score", 0), reverse=True)
    return due[:max_results]


# ── Main ──────────────────────────────────────────────────────────────────────


def run(tz_filter: str | None = None, force_send_email: str | None = None) -> dict[str, int]:
    results = {"sent": 0, "skipped_window": 0, "skipped_cap": 0, "skipped_other": 0, "errors": 0}

    counter = _load_counter()
    today = datetime.now().strftime("%Y-%m-%d")
    if counter.get("date") != today:
        counter = {"date": today, "sent": 0, "by_tz": {}}

    log.info(f"Daily cap: {counter['sent']}/{get_daily_cap()} used today")

    all_leads = get_all_leads()
    due_leads = _get_due_leads(all_leads, force_email=force_send_email)

    if force_send_email:
        before = len(due_leads)
        force_email_lower = force_send_email.strip().lower()
        due_leads = [
            l for l in due_leads if l.get("email", "").strip().lower() == force_email_lower
        ]
        log.info(f"FORCE SEND [{force_send_email}]: {before} → {len(due_leads)} matching leads")
        if not due_leads:
            log.warning(f"FORCE SEND [{force_send_email}] — no matching due lead found")
            return results

    if tz_filter:
        before = len(due_leads)
        due_leads = [l for l in due_leads if infer_timezone(l) == tz_filter]
        log.info(f"TZ filter [{tz_filter}]: {before} → {len(due_leads)} leads")

    if not due_leads:
        log.info("No leads due for email.")
        return results

    log.info(f"Found {len(due_leads)} leads due.")

    # Prioritize: optimal window leads first
    optimal_leads, non_optimal_leads = [], []
    for lead in due_leads:
        tz = infer_timezone(lead)
        lead["_tz"] = tz
        if is_optimal_window(tz):
            optimal_leads.append(lead)
        else:
            non_optimal_leads.append(lead)

    send_queue = optimal_leads + non_optimal_leads
    cap_hit = False
    sent_this_run = 0
    companies_sent_to: set[str] = set()

    for lead in send_queue:
        if sent_this_run >= MAX_PER_RUN:
            log.info(f"Per-run cap ({MAX_PER_RUN}) hit.")
            remaining = len(send_queue) - sent_this_run
            results["skipped_other"] += remaining
            break

        lead_id_str = str(lead["id"])
        email = lead.get("email", "").strip()
        next_step = lead["next_step"]
        tz = lead["_tz"]
        is_force_send = (
            force_send_email is not None
            and email.strip().lower() == force_send_email.strip().lower()
        )

        # Check daily cap
        allowed, counter = check_and_increment(counter, tz)
        if not allowed:
            cap_hit = True
            log.info(f"Daily cap of {get_daily_cap()} reached.")
            results["skipped_cap"] += 1
            break

        company_key = lead.get("company", "").strip().lower()
        if company_key and company_key in companies_sent_to:
            log.info(f"[{lead_id_str}] Skipping {email} — already sent to {company_key} this run")
            _rollback_increment(tz)
            results["skipped_other"] += 1
            continue

        # Check optimal window — skip for force-send leads
        if not is_force_send and not is_optimal_window(tz) and not os.environ.get("BYPASS_WINDOW"):
            next_win = next_optimal_window(tz)
            log.info(f"[{lead_id_str}] {email} ({tz}) — outside window, next: {next_win}")
            _rollback_increment(tz)
            results["skipped_window"] += 1
            continue

        if is_force_send:
            log.warning(f"[FORCE SEND] [{lead_id_str}] {email} — window override in effect")

        log.info(f"[{lead_id_str}] Sending step {next_step} to {email} ({tz})")

        if DRY_RUN:
            content = build_email(next_step, lead)
            subject = content["subject"] if content else "?"
            log.info(f"[DRY RUN] Would send to {email}: step {next_step} — {subject[:60]}")
            _rollback_increment(tz)
            results["skipped_other"] += 1
            continue

        content = build_email(next_step, lead)
        if content is None:
            log.error(f"[{lead_id_str}] build_email returned None for step {next_step}")
            _rollback_increment(tz)
            results["errors"] += 1
            continue

        all_msg_ids_raw = lead.get("all_resend_message_ids", "")
        try:
            all_msg_ids: list[str] = json.loads(all_msg_ids_raw) if all_msg_ids_raw else []
        except (ValueError, TypeError):
            all_msg_ids = []

        if next_step > 1:
            in_reply_to = lead.get("resend_message_id", "").strip() or None
            references = all_msg_ids if all_msg_ids else None
        else:
            in_reply_to = None
            references = None

        idempotency_key = get_idempotency_key(int(lead["id"]), next_step)

        # Stable custom Message-ID for proper threading — format: drip-{lead_id}-{step}@syntolabs.xyz
        stable_msg_id = f"<drip-{lead_id_str}-{next_step}@syntolabs.xyz>"

        try:
            result = send_email(
                to=email,
                subject=content["subject"],
                body=content["body"],
                html_body=content["html_body"],
                idempotency_key=idempotency_key,
                in_reply_to=in_reply_to,
                references=references,
                message_id=stable_msg_id,
            )
        except Exception as e:
            log.error(f"[{lead_id_str}] Send failed for {email}: {e}")
            _rollback_increment(tz)
            results["errors"] += 1
            continue

        # Store our custom Message-ID (returned from send_email), not Resend's internal ID
        sent_msg_id: str = result.get("message_id", "") or result.get("id", "")
        new_all_ids = all_msg_ids + ([sent_msg_id] if sent_msg_id else [])

        new_status = "sequence_complete" if next_step == 4 else "sent"
        awaiting = "True" if next_step == 3 else "False"

        update_lead(
            lead_id_str,
            status=new_status,
            email_sequence_step=next_step,
            last_email_sent_at=datetime.now().isoformat(),
            resend_message_id=sent_msg_id,
            all_resend_message_ids=json.dumps(new_all_ids),
            awaiting_reply_from_us=awaiting,
            subject_variant=content["subject"],
            pipeline_stage="MQL",
        )

        if company_key:
            companies_sent_to.add(company_key)

        log.info(
            f"[{lead_id_str}] Sent step {next_step} to {email} | {counter['sent']}/{get_daily_cap()} today"
        )
        results["sent"] += 1
        sent_this_run += 1

    _save_counter(counter)

    # Cap exhaustion alert
    if cap_hit or counter["sent"] >= get_daily_cap():
        _send_cap_alert(counter["sent"])

    return results


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description="Syntolabs Outbound Drip Sender")
    parser.add_argument(
        "--tz",
        type=str,
        default=None,
        help="Timezone to filter to, e.g. America/New_York, Europe/London. "
        "If set, only leads in that timezone are processed.",
    )
    parser.add_argument(
        "--force-send",
        type=str,
        default=None,
        dest="force_send",
        metavar="EMAIL",
        help="Send to this specific email regardless of send window. "
        "Requires DRY_RUN=false. All other gates (fit score, suppression, "
        "warmup cap, enrichment) still apply. Logs a WARNING on override.",
    )
    args = parser.parse_args()

    if args.force_send and DRY_RUN:
        log.error("--force-send cannot be used with DRY_RUN=true")
        log.error("Set DRY_RUN=false to enable live send, or remove --force-send")
        raise SystemExit(1)

    log.info(f"{'=' * 60}")
    log.info(f"Syntolabs Outbound Drip Sender — {datetime.now().isoformat()}")
    log.info(f"DRY_RUN={DRY_RUN} | Cap={get_daily_cap()} | Max/run={MAX_PER_RUN}")
    log.info(f"Windows: {OPTIMAL_WINDOWS} local time | Days: Tue–Thu")
    if args.tz:
        log.info(f"TZ filter: [{args.tz}] only")
    if args.force_send:
        log.info(f"FORCE SEND: [{args.force_send}] — window check bypassed")
    log.info(f"{'=' * 60}")

    if DRY_RUN:
        log.info("DRY RUN — no emails will be sent")

    counter = _load_counter()
    today = datetime.now().strftime("%Y-%m-%d")
    if counter.get("date") == today:
        log.info(f"Today's usage: {counter['sent']}/{get_daily_cap()}")
    else:
        log.info("New day — counter reset. Full quota available.")

    results = run(tz_filter=args.tz, force_send_email=args.force_send)

    log.info(f"{'=' * 60}")
    log.info(
        f"Done — sent={results['sent']}  "
        f"skipped_window={results['skipped_window']}  "
        f"skipped_cap={results['skipped_cap']}  "
        f"errors={results['errors']}"
    )
    log.info(f"Daily total: {counter.get('sent', 0)}/{get_daily_cap()}")
    log.info(f"{'=' * 60}")


if __name__ == "__main__":
    main()
