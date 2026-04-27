#!/usr/bin/env python3
"""
health_check.py — Syntolabs Email System Health Monitor

Checks system health and sends alerts for:
- High bounce rate (>5%)
- Low open rate (<30%)
- Low reply rate (<5%)
- Webhook processing errors
- SLA breaches in CRM tasks
- Stale leads stuck in pipeline
- Data file integrity

Usage:
    python3 health_check.py           # run all checks
    python3 health_check.py --quiet   # only alert on issues
"""

from __future__ import annotations

import json
import logging
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).parent.parent.parent / ".env")

_root = str(Path(__file__).parent.parent.parent)
if _root not in sys.path:
    sys.path.insert(0, _root)

from email_bud.data import get_all_leads, get_status_counts
from email_bud.crm_tasks import get_tasks, get_summary
from email_bud.send import send_email
from email_bud.shared.base import is_dry_run

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)-8s %(message)s")
log = logging.getLogger(__name__)

ALERT_EMAIL = os.getenv("ALERT_EMAIL", "rhigden@syntolabs.xyz")
DATA_DIR = Path(__file__).parent.parent / "data"


def check_bounce_rate() -> list[str]:
    """Check if bounce rate exceeds 5% threshold."""
    alerts = []
    counts = get_status_counts()
    total_sent = counts.get("sent", 0) + counts.get("bounced", 0) + counts.get("replied", 0)
    bounced = counts.get("bounced", 0)
    if total_sent > 20 and bounced / total_sent > 0.05:
        rate = bounced / total_sent * 100
        alerts.append(
            f"Bounce rate is {rate:.1f}% ({bounced}/{total_sent}) — above 5% threshold. Check email list quality."
        )
    return alerts


def check_open_rate() -> list[str]:
    """Check if open rate is below 30% threshold."""
    alerts = []
    leads = get_all_leads()
    total_sent = sum(
        1
        for l in leads
        if l.get("status", "").strip().lower()
        in ("sent", "replied", "bounced", "complained", "suppressed")
    )
    opened = sum(1 for l in leads if int(l.get("open_count", 0) or 0) > 0)
    if total_sent > 20:
        open_rate = opened / total_sent * 100
        if open_rate < 30:
            alerts.append(
                f"Open rate is {open_rate:.1f}% ({opened}/{total_sent}) — below 30% target. Check subject lines, sender reputation, and spam folder placement."
            )
    return alerts


def check_reply_rate() -> list[str]:
    """Check if reply rate is below 5% threshold."""
    alerts = []
    leads = get_all_leads()
    total_sent = sum(
        1
        for l in leads
        if l.get("status", "").strip().lower()
        in ("sent", "replied", "bounced", "complained", "suppressed")
    )
    replied = sum(1 for l in leads if l.get("status", "").strip().lower() == "replied")
    if total_sent > 20:
        reply_rate = replied / total_sent * 100
        if reply_rate < 5:
            alerts.append(
                f"Reply rate is {reply_rate:.1f}% ({replied}/{total_sent}) — below 5% target. Review email copy, subject lines, and ICP targeting."
            )
    return alerts


def check_sla_breaches() -> list[str]:
    """Check for overdue CRM tasks."""
    alerts = []
    summary = get_summary()
    if summary["overdue"] > 0:
        overdue_tasks = get_tasks(status="open")
        now = datetime.now()
        overdue_details = []
        for t in overdue_tasks:
            due = t.get("due_at")
            if due:
                try:
                    due_dt = datetime.fromisoformat(due)
                    if due_dt.replace(tzinfo=None) < now:
                        hours_late = (now - due_dt.replace(tzinfo=None)).total_seconds() / 3600
                        overdue_details.append(
                            f"  - [{t['type']}] {t.get('email', '')} ({hours_late:.0f}h overdue)"
                        )
                except ValueError:
                    pass
        if overdue_details:
            alerts.append(
                f"{len(overdue_details)} overdue CRM tasks:\n" + "\n".join(overdue_details[:10])
            )
    return alerts


def check_stale_leads() -> list[str]:
    """Check for leads stuck in pipeline for too long."""
    alerts = []
    leads = get_all_leads()
    now = datetime.now()
    stale_count = 0
    for lead in leads:
        if lead.get("status") == "sent":
            updated = lead.get("updated_at", "") or lead.get("last_email_sent_at", "")
            if updated:
                try:
                    dt = datetime.fromisoformat(updated)
                    if (now - dt.replace(tzinfo=None)).days > 30:
                        stale_count += 1
                except ValueError:
                    pass
    if stale_count > 10:
        alerts.append(
            f"{stale_count} leads with status='sent' but no activity in 30+ days. Consider cleanup."
        )
    return alerts


def check_data_integrity() -> list[str]:
    """Check data files exist and are valid."""
    alerts = []
    files_to_check = [
        ("leads.csv", "csv"),
        ("crm_tasks.json", "json"),
        ("daily_sends.json", "json"),
    ]
    for filename, fmt in files_to_check:
        filepath = DATA_DIR / filename
        if not filepath.exists():
            alerts.append(f"Missing data file: {filename}")
            continue
        if filepath.stat().st_size == 0 and filename == "leads.csv":
            alerts.append(f"leads.csv is empty — no leads loaded")
    return alerts


def check_webhook_reachability() -> list[str]:
    """Check if the Tailscale Funnel webhook URL is reachable."""
    import urllib.request
    alerts = []
    funnel_url = os.getenv("TAILSCALE_FUNNEL_URL", "").rstrip("/")
    if not funnel_url:
        log.debug("TAILSCALE_FUNNEL_URL not set, skipping webhook check")
        return alerts
    try:
        req = urllib.request.Request(
            funnel_url + "/health",
            headers={"User-Agent": "healthcheck/1.0"},
            method="GET",
        )
        with urllib.request.urlopen(req, timeout=8) as resp:
            body = resp.read().decode()
            if body.strip() == '{"status":"ok"}':
                log.debug(f"Webhook reachable: {funnel_url}/health")
            else:
                alerts.append(
                    f"Webhook server returned unexpected response: {body.strip()}. "
                    f"Check Flask + Tailscale Funnel on Sonam's laptop."
                )
    except Exception as exc:
        alerts.append(
            f"Webhook server unreachable at {funnel_url}/health — {exc}. "
            f"Check Flask + Tailscale Funnel on Sonam's laptop."
        )
    return alerts


def run(quiet: bool = False) -> None:
    all_alerts: list[str] = []

    checks = [
        ("Bounce Rate", check_bounce_rate),
        ("Open Rate", check_open_rate),
        ("Reply Rate", check_reply_rate),
        ("SLA Breaches", check_sla_breaches),
        ("Stale Leads", check_stale_leads),
        ("Data Integrity", check_data_integrity),
        ("Webhook Reachability", check_webhook_reachability),
    ]

    for name, check_fn in checks:
        try:
            alerts = check_fn()
            if alerts:
                all_alerts.extend(alerts)
                for a in alerts:
                    log.warning(a)
            elif not quiet:
                log.info(f"OK: {name}")
        except Exception as e:
            all_alerts.append(f"{name} check failed: {e}")
            log.error(f"{name} check failed: {e}")

    if all_alerts and ALERT_EMAIL and not is_dry_run():
        body = "Syntolabs Email System Health Report\n\n" + "\n\n".join(all_alerts)
        try:
            send_email(
                to=ALERT_EMAIL,
                subject=f"Health Check: {len(all_alerts)} issue(s) found",
                body=body,
                idempotency_key=f"health-{datetime.now().strftime('%Y-%m-%d-%H')}",
            )
            log.info(f"Alert sent to {ALERT_EMAIL}")
        except Exception as e:
            log.error(f"Failed to send alert: {e}")
    elif not all_alerts:
        log.info("All checks passed — system healthy.")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args()
    run(quiet=args.quiet)
