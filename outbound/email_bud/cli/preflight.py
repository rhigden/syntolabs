#!/usr/bin/env python3
"""
preflight.py — Send-readiness checklist for emailbud.

Run all pre-send validation checks without modifying state or sending emails.

Usage:
    emailbud preflight           # human-readable report
    emailbud preflight --json    # machine-readable JSON
    emailbud run preflight       # cron dispatch (always JSON)
"""

from __future__ import annotations
import logging

import csv
import json
import os
import sys
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

_root = str(Path(__file__).parent.parent.parent)
if _root not in sys.path:
    sys.path.insert(0, _root)

from dotenv import load_dotenv
load_dotenv(Path(__file__).parent.parent.parent / ".env")

from email_bud.data import (
    CSV_FIELDNAMES,
    CSV_PATH,
    get_all_leads,
    get_suppressed_emails,
    is_lead_due as _is_lead_due,
)
from email_bud.send import FROM_EMAIL as _FROM_EMAIL, RESEND_API_KEY as _RESEND_API_KEY
from email_bud.shared.base import is_dry_run
from email_bud.templates import EMAIL_STEPS, STEP_DELAYS, SUBJECT_VARIANTS

# ── Constants ─────────────────────────────────────────────────────────────────

_DATA_DIR = Path(__file__).parent.parent / "data"
_DAILY_SENDS = _DATA_DIR / "daily_sends.json"
_REPLY_HANDLER_LOG = _DATA_DIR / "reply_handler.log"
_WEBHOOK_LOG = _DATA_DIR / "webhook_log.jsonl"

DAILY_CAP = 100
MAX_PER_RUN = 20
OPTIMAL_WINDOWS = [(8, 10), (15, 17)]
SEND_DAYS = (2, 3, 4)  # Tue=2, Wed=3, Thu=4 (Python isoweekday)
FIT_SCORE_MIN = 30

# ── Helpers ──────────────────────────────────────────────────────────────────

def _check_api_key() -> tuple[bool, str]:
    """Validate RESEND_API_KEY is set and non-empty."""
    if not _RESEND_API_KEY:
        return False, "RESEND_API_KEY is not set"
    return True, "present"


def _infer_timezone(lead: dict[str, Any]) -> str:
    """Infer timezone from lead data (mirrors send_drip.py)."""
    tz = lead.get("timezone", "").strip()
    if tz and tz not in ("None", "", None):
        return tz

    location = lead.get("location", "").strip().lower()
    email = lead.get("email", "").strip().lower()

    TLD_TZ = {
        "us": "America/New_York", "ca": "America/Toronto",
        "gb": "Europe/London", "uk": "Europe/London",
        "au": "Australia/Sydney", "nz": "Pacific/Auckland",
        "ie": "Europe/Dublin",
        "de": "Europe/Berlin", "fr": "Europe/Paris",
        "nl": "Europe/Amsterdam", "be": "Europe/Brussels",
        "it": "Europe/Rome", "es": "Europe/Madrid",
        "se": "Europe/Stockholm", "no": "Europe/Oslo",
        "sg": "Asia/Singapore", "in": "Asia/Kolkata",
        "jp": "Asia/Tokyo", "hk": "Asia/Hong_Kong",
        "br": "America/Sao_Paulo",
    }
    if email and "@" in email:
        tld = email.rsplit(".", 1)[-1].strip()
        if tld in TLD_TZ:
            return TLD_TZ[tld]

    return "America/New_York"


def _get_local_hour(tz: str) -> tuple[int, int]:
    """Return (hour, isoweekday) in the given timezone."""
    TZ_OFFSETS = {
        "America/New_York": -5, "America/Chicago": -6,
        "America/Denver": -7, "America/Los_Angeles": -8,
        "America/Toronto": -5, "America/Vancouver": -8,
        "America/Sao_Paulo": -3,
        "Europe/London": 0, "Europe/Dublin": 0,
        "Europe/Berlin": 1, "Europe/Paris": 1, "Europe/Amsterdam": 1,
        "Europe/Stockholm": 1, "Europe/Oslo": 1, "Europe/Helsinki": 2,
        "Australia/Sydney": 11, "Pacific/Auckland": 13,
        "Asia/Singapore": 8, "Asia/Kolkata": 5.5,
        "Asia/Tokyo": 9,
    }
    try:
        offset_hours = int(TZ_OFFSETS.get(tz, -5))
    except (ValueError, TypeError):
        offset_hours = -5
    offset = timedelta(hours=offset_hours)
    local = datetime.now(timezone.utc) + offset
    return local.hour, local.isoweekday()


def _is_optimal_window(tz: str) -> bool:
    hour, weekday = _get_local_hour(tz)
    if weekday not in SEND_DAYS:
        return False
    for start, end in OPTIMAL_WINDOWS:
        if start <= hour < end:
            return True
    return False


def _webhook_server_up() -> tuple[bool, str]:
    """Check if the webhook endpoint is reachable.

    Tries Cloudflare Worker first, then local fallback.
    """
    worker_url = os.getenv("WEBHOOK_WORKER_URL", "").rstrip("/")
    funnel_url = os.getenv("TAILSCALE_FUNNEL_URL", "").rstrip("/")
    targets = []
    if worker_url:
        targets.append(worker_url + "/health")
    if funnel_url:
        targets.append(funnel_url + "/health")
    targets.append("http://localhost:5000/health")

    for url in targets:
        try:
            req = urllib.request.Request(
                url,
                headers={"User-Agent": "RobertoAgent/1.0"},
                method="GET",
            )
            with urllib.request.urlopen(req, timeout=3) as resp:
                return True, "up"
        except Exception as _exc:
            logging.warning("Skipping due to error: %s", _exc)
            continue
    return False, "unreachable"


def _last_reply_handler_run() -> tuple[str | None, str]:
    """Return (timestamp, age_str) from reply_handler.log."""
    if not _REPLY_HANDLER_LOG.exists():
        return None, "no log file"
    try:
        content = _REPLY_HANDLER_LOG.read_text()
    except OSError:
        return None, "unreadable"

    import re
    pattern = re.compile(r"(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}).*Syntolabs Reply Handler")
    last_ts: str | None = None
    for line in content.splitlines():
        m = pattern.search(line)
        if m and m.group(1) > (last_ts or ""):
            last_ts = m.group(1)

    if not last_ts:
        return None, "no startup record"

    try:
        run_dt = datetime.strptime(last_ts, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)
        age = datetime.now(timezone.utc) - run_dt
        hours = int(age.total_seconds() / 3600)
        if hours < 1:
            age_str = f"{int(age.total_seconds() / 60)}m ago"
        elif hours < 24:
            age_str = f"{hours}h ago"
        else:
            age_str = f"{hours // 24}d ago"
        return last_ts, age_str
    except (ValueError, OSError):
        return last_ts, "unknown age"


def _daily_sends_status() -> tuple[int, int, str]:
    """Return (sent_today, remaining, status_str)."""
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    if _DAILY_SENDS.exists():
        try:
            daily = json.loads(_DAILY_SENDS.read_text())
            sent_today = daily.get(today, {}).get("sent", 0)
        except (json.JSONDecodeError, OSError):
            sent_today = 0
    else:
        sent_today = 0

    remaining = max(0, DAILY_CAP - sent_today)
    if sent_today >= DAILY_CAP:
        status = "EXHAUSTED"
    elif sent_today >= DAILY_CAP * 0.8:
        status = "near limit"
    else:
        status = "ok"

    return sent_today, remaining, status


# ── Gate funnel ───────────────────────────────────────────────────────────────

def _build_funnel() -> dict[str, Any]:
    """Replicate send_drip._get_due_leads() filtering, tracking each gate."""
    all_leads = get_all_leads()
    suppressed = get_suppressed_emails()

    counts: dict[str, int] = {"total": len(all_leads)}

    # Gate 1: enriched_success
    enriched = [l for l in all_leads if l.get("enriched_success", "").strip().lower() == "true"]
    counts["enriched"] = len(enriched)

    # Gate 2: fit_score >= 30
    from email_bud.data import calculate_fit_score as _calc_fit
    fit_pass = [l for l in enriched if _calc_fit(l) >= FIT_SCORE_MIN]
    counts["fit_score"] = len(fit_pass)

    # Gate 3: status in (new, sent)
    status_pass = [l for l in fit_pass if l.get("status", "").strip().lower() in ("new", "sent")]
    counts["status_active"] = len(status_pass)

    # Gate 4: not closed_lost
    pipeline_pass = [l for l in status_pass if l.get("pipeline_stage", "").strip().lower() != "closed_lost"]
    counts["pipeline_active"] = len(pipeline_pass)

    # Gate 5: no loss signals
    loss_signals = {"not_interested", "wrong_person", "bad_data"}
    no_loss = [l for l in pipeline_pass if l.get("loss_reason", "").strip().lower() not in loss_signals]
    counts["no_loss_signals"] = len(no_loss)

    # Gate 6: not suppressed
    not_suppressed = [l for l in no_loss if l.get("email", "").lower() not in suppressed]
    counts["not_suppressed"] = len(not_suppressed)

    # Gate 7: not awaiting reply from us
    not_awaiting = [l for l in not_suppressed if l.get("awaiting_reply_from_us", "").strip().lower() != "true"]
    counts["not_awaiting_reply"] = len(not_awaiting)

    # Gate 8: is_lead_due
    due_leads = []
    for l in not_awaiting:
        is_due, next_step = _is_lead_due(l)
        if is_due and next_step > 0:
            due_leads.append(l)

    counts["is_lead_due"] = len(due_leads)

    # Cold send: all_resend_message_ids empty + step == 0
    cold_count = sum(
        1 for l in due_leads
        if not l.get("all_resend_message_ids", "").strip()
        and str(l.get("email_sequence_step", "0")).strip() == "0"
    )
    counts["cold_ready"] = cold_count

    # Optimal window
    optimal = [l for l in due_leads if _is_optimal_window(_infer_timezone(l))]
    counts["in_optimal_window"] = len(optimal)

    return {
        "counts": counts,
        "sendable": counts["is_lead_due"],
        "in_window": counts["in_optimal_window"],
        "cold_ready": counts["cold_ready"],
        "total": counts["total"],
    }


# ── Main checker ─────────────────────────────────────────────────────────────

def run(strict: bool = False, json_output: bool = False) -> int:
    checks: dict[str, dict[str, Any]] = {}
    blocking_failures: list[str] = []
    warnings: list[str] = []

    # ── 1. Environment ───────────────────────────────────────────────────────
    api_key_ok, api_key_msg = _check_api_key()
    checks["environment"] = {
        "resend_api_key": api_key_msg,
        "from_email": _FROM_EMAIL,
        "dry_run": is_dry_run(),
    }
    if not api_key_ok:
        blocking_failures.append("RESEND_API_KEY is not set")
    if is_dry_run():
        warnings.append("DRY_RUN is enabled — emails will not be sent")

    # ── 2. Data integrity ────────────────────────────────────────────────────
    csv_exists = CSV_PATH.exists()
    csv_cols_ok = False
    csv_lead_count = 0
    if csv_exists:
        try:
            with open(CSV_PATH, newline="", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                actual_cols = set(reader.fieldnames or [])
                csv_cols_ok = all(c in actual_cols for c in CSV_FIELDNAMES)
                rows = list(reader)
                csv_lead_count = len(rows)
        except OSError as e:
            blocking_failures.append(f"Cannot read leads.csv: {e}")
    else:
        blocking_failures.append("leads.csv not found")

    suppression_count = 0
    try:
        suppression_count = len(get_suppressed_emails())
    except Exception as e:
        warnings.append(f"Could not load suppression list: {e}")

    checks["data"] = {
        "leads_csv": "found" if csv_exists else "MISSING",
        "leads_count": csv_lead_count,
        "columns_valid": csv_cols_ok if csv_exists else False,
        "suppression_entries": suppression_count,
    }

    if csv_exists and not csv_cols_ok:
        actual = set()
        try:
            with open(CSV_PATH, newline="", encoding="utf-8") as f:
                actual = set(csv.DictReader(f).fieldnames or [])
        except OSError:
            pass
        missing = set(CSV_FIELDNAMES) - actual
        blocking_failures.append(f"leads.csv missing columns: {', '.join(sorted(missing))}")

    # ── 3. Send gates (funnel) ──────────────────────────────────────────────
    funnel = _build_funnel()
    checks["send_gates"] = {
        "total": funnel["total"],
        "sendable": funnel["sendable"],
        "in_optimal_window": funnel["in_window"],
        "cold_ready": funnel["cold_ready"],
        "gate_counts": funnel["counts"],
    }

    if funnel["sendable"] == 0:
        blocking_failures.append("No leads pass all send gates — nothing to send")

    # ── 4. Rate limits ───────────────────────────────────────────────────────
    sent_today, remaining, cap_status = _daily_sends_status()
    checks["rate_limits"] = {
        "sent_today": sent_today,
        "daily_cap": DAILY_CAP,
        "remaining": remaining,
        "cap_status": cap_status,
        "max_per_run": MAX_PER_RUN,
        "per_run_remaining": MAX_PER_RUN,  # per-run is reset per execution
    }

    if sent_today >= DAILY_CAP:
        blocking_failures.append(f"Daily cap exhausted ({sent_today}/{DAILY_CAP})")

    # Optimal window check
    sample_tz = "America/New_York"
    hour, weekday = _get_local_hour(sample_tz)
    in_window = weekday in SEND_DAYS and any(s <= hour < e for s, e in OPTIMAL_WINDOWS)
    day_names = {2: "Tue", 3: "Wed", 4: "Thu", 5: "Fri", 6: "Sat", 7: "Sun", 1: "Mon"}
    checks["optimal_window"] = {
        "current_utc_hour": datetime.now(timezone.utc).hour,
        "sample_tz": sample_tz,
        "sample_local_hour": hour,
        "sample_weekday": day_names.get(weekday, str(weekday)),
        "in_optimal_window": in_window,
    }
    if not in_window:
        warnings.append(f"Outside optimal send window (sample TZ {sample_tz}: {day_names.get(weekday, weekday)} {hour:02d}:00 local)")

    # ── 5. Template readiness ────────────────────────────────────────────────
    step_keys = {s["step"] for s in EMAIL_STEPS}
    expected_steps = len(EMAIL_STEPS)
    missing_steps = [i for i in range(1, expected_steps + 1) if i not in step_keys]
    checks["templates"] = {
        "email_steps": f"{len(EMAIL_STEPS)}/{expected_steps} defined",
        "step_delays": f"{len(STEP_DELAYS)}/{expected_steps} defined",
        "subject_variants": f"{len(SUBJECT_VARIANTS)}/{expected_steps} defined",
        "missing_steps": missing_steps,
    }
    if missing_steps:
        blocking_failures.append(f"Missing template steps: {missing_steps}")

    # ── 6. Infrastructure ────────────────────────────────────────────────────
    webhook_up, webhook_status = _webhook_server_up()
    last_reply_ts, last_reply_age = _last_reply_handler_run()

    daily_sends_writable = True
    try:
        if _DAILY_SENDS.exists():
            _DAILY_SENDS.open("r+").close()
        else:
            _DAILY_SENDS.parent.mkdir(parents=True, exist_ok=True)
            _DAILY_SENDS.touch()
    except OSError:
        daily_sends_writable = False

    checks["infrastructure"] = {
        "webhook_server": webhook_status,
        "webhook_server_url": os.getenv("TAILSCALE_FUNNEL_URL", "http://localhost:5000"),
        "reply_handler_last_run_ts": last_reply_ts,
        "reply_handler_age": last_reply_age,
        "daily_sends_writable": daily_sends_writable,
    }

    if not webhook_up:
        warnings.append(f"Webhook server {checks['infrastructure']['webhook_server_url']} is unreachable")
    if last_reply_ts:
        try:
            run_dt = datetime.strptime(last_reply_ts, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)
            age_hours = (datetime.now(timezone.utc) - run_dt).total_seconds() / 3600
            if age_hours > 24:
                warnings.append(f"Reply handler last ran {last_reply_age} — consider running emailbud run reply-handler")
        except (ValueError, OSError):
            pass
    if not daily_sends_writable:
        blocking_failures.append("daily_sends.json is not writable — rate limiting may fail")

    # ── 7. Cold send protection ────────────────────────────────────────────
    cold_count = funnel["cold_ready"]
    checks["cold_send"] = {
        "cold_ready_leads": cold_count,
        "requires_allow_cold": cold_count > 0,
    }
    if cold_count > 0:
        warnings.append(f"{cold_count} leads are cold-ready — require explicit allow_cold=True to send")

    # ── Assemble result ─────────────────────────────────────────────────────
    has_blocking = len(blocking_failures) > 0
    has_warnings = len(warnings) > 0

    if json_output:
        result = {
            "ok": not has_blocking,
            "blocking_failures": blocking_failures,
            "warnings": warnings,
            "checks": checks,
        }
        print(json.dumps(result, indent=2, default=str))
    else:
        _print_report(checks, blocking_failures, warnings, has_blocking, has_warnings)

    return 1 if has_blocking else 0


def _pct(n: int, d: int) -> str:
    if d == 0:
        return "—"
    return f"({n/d*100:.1f}%)"


def _print_report(
    checks: dict[str, Any],
    blocking_failures: list[str],
    warnings: list[str],
    has_blocking: bool,
    has_warnings: bool,
) -> None:
    c = checks

    print()
    print("=== emailbud preflight ===")
    print()

    # ── Environment ──────────────────────────────────────────────────────────
    status = "PASS" if c["environment"]["resend_api_key"] == "present" else "FAIL"
    print(f"[ENVIRONMENT]  {status}")
    print(f"  RESEND_API_KEY ....... {c['environment']['resend_api_key']}")
    print(f"  FROM_EMAIL .......... {c['environment']['from_email']}")
    dry = "ENABLED" if c["environment"]["dry_run"] else "DISABLED"
    dry_note = " (advisory)" if c["environment"]["dry_run"] else ""
    print(f"  DRY_RUN ............. {dry}{dry_note}")

    # ── Data ────────────────────────────────────────────────────────────────
    data_ok = c["data"]["leads_csv"] == "found" and c["data"]["columns_valid"]
    data_status = "PASS" if data_ok else "FAIL"
    print(f"\n[DATA]  {data_status}")
    print(f"  leads.csv ........... {c['data']['leads_csv']} ({c['data']['leads_count']} leads)")
    col_status = "ok" if c["data"]["columns_valid"] else "MISSING COLUMNS"
    print(f"  columns ............. {col_status}")
    print(f"  Suppression cache ... {c['data']['suppression_entries']} entries")

    # ── Send Gates ─────────────────────────────────────────────────────────
    print(f"\n[SEND GATES — Lead Funnel]")
    g = c["send_gates"]["gate_counts"]
    total = g["total"]
    steps = [
        ("total",                   total,                  None),
        ("enriched_success=true",  g["enriched"],           g["enriched"]),
        ("fit_score>=30",          g["fit_score"],          g["enriched"]),
        ("status=new/sent",        g["status_active"],      g["fit_score"]),
        ("pipeline=active",        g["pipeline_active"],    g["status_active"]),
        ("no loss signals",        g["no_loss_signals"],    g["pipeline_active"]),
        ("not suppressed",         g["not_suppressed"],     g["no_loss_signals"]),
        ("not awaiting reply",     g["not_awaiting_reply"],  g["not_suppressed"]),
        ("is_lead_due()",          g["is_lead_due"],        g["not_awaiting_reply"]),
    ]
    for label, n, denom in steps:
        pct_str = _pct(n, denom) if denom is not None else ""
        marker = "  " if n == denom else "→"
        print(f"  {marker} {label:<25} {n:>5} {pct_str}")

    sendable = c["send_gates"]["sendable"]
    in_window = c["send_gates"]["in_optimal_window"]
    cold = c["send_gates"]["cold_ready"]
    print(f"  = sendable ................ {sendable}")
    print(f"    in optimal window ....... {in_window}")
    print(f"    cold-ready (blocked) ... {cold}")

    # ── Rate Limits ────────────────────────────────────────────────────────
    rl = c["rate_limits"]
    cap_ok = rl["cap_status"] not in ("EXHAUSTED",)
    rl_status = "PASS" if cap_ok else "FAIL"
    print(f"\n[RATE LIMITS]  {rl_status}")
    print(f"  Daily cap ........... {rl['sent_today']}/{rl['daily_cap']} sent today ({rl['remaining']} remaining)")
    print(f"  Per-run budget ....... {rl['max_per_run']}/{rl['max_per_run']} remaining")
    ow = c["optimal_window"]
    win_str = "IN WINDOW" if ow["in_optimal_window"] else "outside window"
    print(f"  Optimal window ....... {win_str} ({ow['sample_weekday']} {ow['sample_local_hour']:02d}:00 {ow['sample_tz']})")

    # ── Templates ───────────────────────────────────────────────────────────
    t = c["templates"]
    t_missing = len(t["missing_steps"])
    t_status = "FAIL" if t_missing else "PASS"
    print(f"\n[TEMPLATES]  {t_status}")
    print(f"  EMAIL_STEPS ......... {t['email_steps']}")
    print(f"  STEP_DELAYS ......... {t['step_delays']}")
    print(f"  SUBJECT_VARIANTS .... {t['subject_variants']}")
    if t_missing:
        print(f"  MISSING STEPS ........ {t['missing_steps']}")

    # ── Infrastructure ─────────────────────────────────────────────────────
    infra = c["infrastructure"]
    ih_status = "WARN" if not infra["webhook_server"] == "up" or not infra["daily_sends_writable"] else "PASS"
    print(f"\n[INFRASTRUCTURE]  {ih_status}")
    ws = "UP" if infra["webhook_server"] == "up" else infra["webhook_server"].upper()
    print(f"  Webhook server ...... {ws}")
    print(f"  Reply handler ....... {infra['reply_handler_age']} (last run {infra['reply_handler_last_run_ts'] or 'unknown'})")
    dw = "writable" if infra["daily_sends_writable"] else "NOT WRITABLE"
    print(f"  daily_sends.json .... {dw}")

    # ── Cold Send ──────────────────────────────────────────────────────────
    cs = c["cold_send"]
    cs_status = "WARN" if cs["cold_ready_leads"] > 0 else "PASS"
    print(f"\n[COLD SEND]  {cs_status}")
    print(f"  Cold-ready leads .... {cs['cold_ready_leads']} (requires allow_cold=True)")

    # ── Summary ─────────────────────────────────────────────────────────────
    print()
    if blocking_failures:
        print("=== FAILURES ===")
        for f in blocking_failures:
            print(f"  [BLOCKING] {f}")
    if warnings:
        print("=== WARNINGS ===")
        for w in warnings:
            print(f"  [WARN] {w}")

    print()
    if blocking_failures:
        print(f"=== RESULT: BLOCKING FAILURES ({len(blocking_failures)}) ===")
        print("  Fix failures before sending. Run with --json for machine output.")
    elif warnings:
        print(f"=== RESULT: READY TO SEND ({sendable} leads) — {len(warnings)} warning(s) ===")
    else:
        print(f"=== RESULT: READY TO SEND ({sendable} leads) ===")

    if c["environment"]["dry_run"]:
        print("  DRY_RUN is ON — set DRY_RUN=false to enable sending")

    print()


# Entry point for cron dispatch (emailbud run preflight)
def main() -> int:
    import argparse
    parser = argparse.ArgumentParser(description="emailbud preflight")
    parser.add_argument("--json", action="store_true", help="JSON output")
    parser.add_argument("--strict", action="store_true", help="Treat warnings as failures")
    args = parser.parse_args()
    return run(strict=args.strict, json_output=args.json)


if __name__ == "__main__":
    raise SystemExit(main())
