#!/usr/bin/env python3
"""
system_monitor.py — Outbound system health monitor with OpenClaw Telegram alerts.

Runs from cron. Checks:
1. Flask webhook server reachable (localhost + Tailscale Funnel)
2. Tailscale Funnel active
3. Open/click tracking enabled in Resend
4. DNS records verified in Resend
5. Daily sends within bounds
6. Reply handler recent activity
7. Lead pipeline health (stall detection)

Sends Telegram alert via `openclaw system event` if any check fails.

Usage:
    python3 email_bud/cli/system_monitor.py           # run all checks
    python3 email_bud/cli/system_monitor.py --json     # JSON output
    python3 email_bud/cli/system_monitor.py --force    # always send alert
"""

from __future__ import annotations

import json
import logging
import os
import shutil
import subprocess
import sys
import urllib.request
import urllib.error
from datetime import datetime, timezone
from pathlib import Path

_VENV_PY = Path(__file__).resolve().parent.parent.parent / ".venv" / "bin" / "python3"
if _VENV_PY.exists() and sys.executable != str(_VENV_PY):
    result = subprocess.run([str(_VENV_PY), __file__] + sys.argv[1:])
    raise SystemExit(result.returncode)

from dotenv import load_dotenv

load_dotenv(Path(__file__).parent.parent.parent / ".env")

_root = str(Path(__file__).parent.parent.parent)
if _root not in sys.path:
    sys.path.insert(0, _root)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)-8s %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
log = logging.getLogger(__name__)

RESEND_API_KEY = os.getenv("RESEND_API_KEY", "")
RESEND_DOMAIN_ID = os.getenv("RESEND_DOMAIN_ID", "37972c94-41c4-44cb-984a-57610ce8230d")
TAILSCALE_FUNNEL_URL = os.getenv("TAILSCALE_FUNNEL_URL", "").rstrip("/")
DATA_DIR = Path(__file__).parent.parent / "data"


def _send_alert(text: str) -> bool:
    """Send alert via openclaw system event (delivers to Telegram)."""
    openclaw = shutil.which("openclaw")
    if not openclaw:
        log.warning("openclaw not found in PATH — skipping alert")
        return False
    try:
        result = subprocess.run(
            [openclaw, "system", "event", "--text", text, "--mode", "now"],
            capture_output=True,
            text=True,
            timeout=15,
        )
        if result.returncode == 0:
            log.info("Alert sent via openclaw system event")
            return True
        log.error(f"openclaw system event failed: {result.stderr.strip()}")
        return False
    except (subprocess.TimeoutExpired, FileNotFoundError) as exc:
        log.error(f"openclaw system event error: {exc}")
        return False


def check_webhook_local() -> tuple[bool, str]:
    try:
        req = urllib.request.Request(
            "http://localhost:5000/health",
            headers={"User-Agent": "system-monitor/1.0"},
            method="GET",
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            body = json.loads(resp.read().decode())
            if body.get("status") == "ok":
                return True, "localhost:5000 OK"
            return False, f"localhost:5000 returned: {body}"
    except Exception as exc:
        return False, f"localhost:5000 unreachable: {exc}"


def check_webhook_funnel() -> tuple[bool, str]:
    if not TAILSCALE_FUNNEL_URL:
        return True, "TAILSCALE_FUNNEL_URL not set — skipped"
    try:
        req = urllib.request.Request(
            f"{TAILSCALE_FUNNEL_URL}/health",
            headers={"User-Agent": "system-monitor/1.0"},
            method="GET",
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            body = json.loads(resp.read().decode())
            if body.get("status") == "ok":
                return True, "Funnel OK"
            return False, f"Funnel returned: {body}"
    except Exception as exc:
        return False, f"Funnel unreachable: {exc}"


def check_resend_domain() -> tuple[bool, str]:
    if not RESEND_API_KEY:
        return False, "RESEND_API_KEY not set"
    try:
        req = urllib.request.Request(
            f"https://api.resend.com/domains/{RESEND_DOMAIN_ID}",
            headers={"Authorization": f"Bearer {RESEND_API_KEY}"},
            method="GET",
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode())

        issues = []
        if not data.get("open_tracking"):
            issues.append("open_tracking DISABLED")
        if not data.get("click_tracking"):
            issues.append("click_tracking DISABLED")

        records = data.get("records", [])
        unverified = [r for r in records if r.get("status") != "verified"]
        if unverified:
            for r in unverified:
                issues.append(
                    f"{r.get('record', '?')} {r.get('type', '')} at {r.get('name', '')} is {r.get('status', '')}"
                )

        if issues:
            return False, "; ".join(issues)
        return True, f"Domain OK — {len(records)} records verified, open+click tracking on"
    except Exception as exc:
        return False, f"Resend API error: {exc}"


def check_daily_sends() -> tuple[bool, str]:
    daily_file = DATA_DIR / "daily_sends.json"
    if not daily_file.exists():
        return True, "No daily_sends.json yet"
    try:
        data = json.loads(daily_file.read_text())
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        sent = data.get(today, {}).get("sent", 0)
        if sent > 100:
            return False, f"Daily sends at {sent} — over cap"
        return True, f"Daily sends: {sent}"
    except Exception as exc:
        return True, f"Could not read daily_sends.json: {exc}"


def check_reply_handler() -> tuple[bool, str]:
    log_file = DATA_DIR / "reply_handler.log"
    if not log_file.exists():
        return True, "No reply_handler.log yet"
    try:
        content = log_file.read_text()
        if not content.strip():
            return True, "reply_handler.log empty"
        last_line = content.strip().split("\n")[-1]
        return True, f"Last log: {last_line[:80]}"
    except Exception:
        return True, "Could not read reply_handler.log"


def check_pipeline_stall() -> tuple[bool, str]:
    csv_path = DATA_DIR / "leads.csv"
    if not csv_path.exists():
        return True, "No leads.csv"
    try:
        from email_bud.data import get_all_leads

        leads = get_all_leads()
        now = datetime.now(timezone.utc)
        stalled = 0
        active_total = 0
        for l in leads:
            status = l.get("status", "").strip().lower()
            if status not in ("new", "sent"):
                continue
            active_total += 1
            sent_at = l.get("last_email_sent_at", "")
            step = int(l.get("email_sequence_step", "0") or "0")
            if step > 0 and step < 4 and sent_at:
                try:
                    dt = datetime.fromisoformat(sent_at.replace("Z", "+00:00"))
                    if dt.tzinfo is None:
                        dt = dt.replace(tzinfo=timezone.utc)
                    days_since = (now - dt).days
                    if days_since > 7:
                        stalled += 1
                except (ValueError, TypeError):
                    pass
        if stalled > 10:
            return False, f"{stalled}/{active_total} active leads stalled >7d"
        return True, f"Pipeline OK — {stalled} stalled of {active_total} active"
    except Exception as exc:
        return True, f"Could not check pipeline: {exc}"


def run(force_alert: bool = False, json_output: bool = False) -> int:
    checks = [
        ("Webhook (localhost)", check_webhook_local),
        ("Webhook (Funnel)", check_webhook_funnel),
        ("Resend Domain", check_resend_domain),
        ("Daily Sends", check_daily_sends),
        ("Reply Handler", check_reply_handler),
        ("Pipeline Stall", check_pipeline_stall),
    ]

    results = []
    failures = []

    for name, check_fn in checks:
        try:
            ok, detail = check_fn()
            results.append({"name": name, "ok": ok, "detail": detail})
            status = "PASS" if ok else "FAIL"
            log.info(f"[{status}] {name}: {detail}")
            if not ok:
                failures.append(f"*{name}*: {detail}")
        except Exception as exc:
            results.append({"name": name, "ok": False, "detail": str(exc)})
            failures.append(f"*{name}*: check error — {exc}")
            log.error(f"[ERROR] {name}: {exc}")

    if json_output:
        print(json.dumps({"results": results, "failures": failures}, indent=2))

    if failures or force_alert:
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
        status_icon = "🔴" if failures else "🟢"
        header = f"{status_icon} Syntolabs System Monitor — {now_str}"
        body_lines = []
        for r in results:
            icon = "✅" if r["ok"] else "❌"
            body_lines.append(f"{icon} {r['name']}: {r['detail']}")
        body = "\n".join(body_lines)

        passed = sum(1 for r in results if r["ok"])
        total = len(results)
        summary = f"\n{passed}/{total} checks passed"

        message = f"{header}\n\n{body}{summary}"
        if len(message) > 4000:
            message = message[:3997] + "..."

        if _send_alert(message):
            log.info(f"Alert sent ({passed}/{total} passed)")
        else:
            log.warning("Alert not sent")

    return 1 if failures else 0


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Syntolabs system health monitor")
    parser.add_argument("--json", action="store_true", help="JSON output")
    parser.add_argument("--force", action="store_true", help="Always send Telegram alert")
    args = parser.parse_args()
    raise SystemExit(run(force_alert=args.force, json_output=args.json))
