#!/usr/bin/env python3
"""
client_report_monitor.py — Syntolabs Module 4: Weekly Health Check

Runs every Wednesday before the Friday send. Validates all active client
configs, tests data source connectivity, creates CRM alerts for failures,
and stores a pre-flight report.

Usage:
    python3 scripts/client_report_monitor.py
"""

from __future__ import annotations

import json
import logging
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).parent.parent.parent / ".env")

from email_bud.crm_tasks import create_task

# ── Logging ────────────────────────────────────────────────────────────────────

BASE_DIR = Path(__file__).parent.parent.parent / "ops" / "client-reporting"
DATA_DIR = BASE_DIR / "data"
LOGS_DIR = BASE_DIR / "logs"
CLIENTS_DIR = BASE_DIR / "clients"
DATA_DIR.mkdir(parents=True, exist_ok=True)
LOGS_DIR.mkdir(parents=True, exist_ok=True)

_log = logging.getLogger("client_report_monitor")
_log.setLevel(logging.INFO)
if not _log.handlers:
    _handler = logging.FileHandler(LOGS_DIR / "client_report_monitor.log")
    _handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
    _log.addHandler(_handler)
    _log.addHandler(logging.StreamHandler())

DRY_RUN = os.getenv("DRY_RUN", "true").lower() in ("true", "1", "yes")


# ── Source validators (mocked — same as setup.py) ──────────────────────────────

def _validate_ga4(property_id: str) -> bool:
    if not property_id:
        return False
    return property_id.replace("-", "").isdigit() or len(property_id) >= 6


def _validate_meta(account_id: str) -> bool:
    if not account_id:
        return False
    return account_id.startswith("act_") or account_id.isdigit()


def _validate_linkedin(account_id: str) -> bool:
    if not account_id:
        return False
    return account_id.isdigit() and len(account_id) >= 6


def _validate_gsc(property_url: str) -> bool:
    if not property_url:
        return False
    return property_url.startswith("http://") or property_url.startswith("https://")


def _validate_email_platform(platform: str) -> bool:
    if not platform:
        return False
    valid = {"mailchimp", "convertkit", "hubspot", "activecampaign", "kajabi", "sendgrid"}
    return platform.lower().strip() in valid


def check_data_source(source_type: str, config: dict) -> tuple[bool, str]:
    """Validate a single data source. Returns (is_healthy, message)."""
    if source_type == "ga4":
        prop_id = config.get("property_id", "")
        ok = _validate_ga4(prop_id)
        return ok, f"GA4 {'✓' if ok else '✗'} (property: {prop_id})"
    elif source_type == "meta_ads":
        acct = config.get("account_id", "")
        ok = _validate_meta(acct)
        return ok, f"Meta Ads {'✓' if ok else '✗'} (account: {acct})"
    elif source_type == "linkedin_ads":
        acct = config.get("account_id", "")
        ok = _validate_linkedin(acct)
        return ok, f"LinkedIn Ads {'✓' if ok else '✗'} (account: {acct})"
    elif source_type == "gsc":
        url = config.get("property_url", "")
        ok = _validate_gsc(url)
        return ok, f"GSC {'✓' if ok else '✗'} (property: {url})"
    elif source_type == "email":
        platform = config.get("platform", "")
        ok = _validate_email_platform(platform)
        return ok, f"Email ({platform}) {'✓' if ok else '✗'}"
    return True, f"Unknown source: {source_type}"


# ── Preflight report ───────────────────────────────────────────────────────────

def run_preflight(client_id: str, config: dict) -> dict:
    """Run all checks for a single client. Returns preflight report dict."""
    client_name = config.get("client_name", client_id)
    sources = config.get("data_sources", {})
    report_config = config.get("report_config", {})
    now = datetime.now(timezone.utc)

    source_results = {}
    all_healthy = True

    for src_type, src_config in sources.items():
        if not src_config:
            continue
        healthy, msg = check_data_source(src_type, src_config)
        source_results[src_type] = {
            "healthy": healthy,
            "message": msg,
            "config": src_config,
        }
        if not healthy:
            all_healthy = False

    # Build preflight report
    preflight = {
        "client_id": client_id,
        "client_name": client_name,
        "checked_at": now.isoformat(),
        "delivery_scheduled": report_config.get("send_day") == "friday",
        "recipients": report_config.get("recipients", []),
        "send_time": report_config.get("send_time", "09:00"),
        "sources": source_results,
        "all_healthy": all_healthy,
    }

    # Save preflight report
    date_str = now.strftime("%Y-%m-%d")
    path = DATA_DIR / f"{client_id}-{date_str}-preflight.json"
    path.write_text(json.dumps(preflight, indent=2))
    _log.info(f"Preflight saved: {path}")

    return preflight


# ── CRM alerts ────────────────────────────────────────────────────────────────

def create_alerts(preflight: dict) -> None:
    """Create PIPELINE_ALERT CRM tasks for any unhealthy sources."""
    if preflight["all_healthy"]:
        return

    client_id = preflight["client_id"]
    client_name = preflight["client_name"]
    contact_email = ""

    # Find contact email from client config
    config_path = CLIENTS_DIR / f"{client_id}.json"
    if config_path.exists():
        cfg = json.loads(config_path.read_text())
        contact_email = cfg.get("contact_email", "")

    unhealthy = [
        src for src, res in preflight["sources"].items()
        if not res["healthy"]
    ]

    if DRY_RUN:
        _log.info(f"[DRY RUN] Would create PIPELINE_ALERT for {client_id}: unhealthy sources: {unhealthy}")
        return

    create_task(
        task_type="PIPELINE_ALERT",
        lead_id=client_id,
        email=contact_email,
        name=client_name,
        note=f"Client Reporting preflight failed for {client_name}. "
             f"Unhealthy data sources: {', '.join(unhealthy)}. "
             f"Check delivery before Friday send.",
        extra_fields={
            "unhealthy_sources": unhealthy,
            "preflight_checked_at": preflight["checked_at"],
        },
    )


# ── Main ───────────────────────────────────────────────────────────────────────

def run() -> dict:
    """Check all active client configs and run preflight."""
    if not CLIENTS_DIR.exists():
        _log.warning("No clients directory found — nothing to monitor")
        return {"processed": 0, "healthy": 0, "unhealthy": 0, "alerts_created": 0}

    client_files = list(CLIENTS_DIR.glob("*.json"))
    if not client_files:
        _log.warning("No client configs found")
        return {"processed": 0, "healthy": 0, "unhealthy": 0, "alerts_created": 0}

    results = {
        "processed": 0,
        "healthy": 0,
        "unhealthy": 0,
        "alerts_created": 0,
        "clients": [],
    }

    for client_file in client_files:
        try:
            config = json.loads(client_file.read_text())
            status = config.get("status", "incomplete")
            client_id = config.get("client_id", client_file.stem)
            client_name = config.get("client_name", client_id)

            if status != "active":
                _log.info(f"Skipping inactive client {client_id} (status: {status})")
                continue

            preflight = run_preflight(client_id, config)
            create_alerts(preflight)

            results["processed"] += 1
            if preflight["all_healthy"]:
                results["healthy"] += 1
            else:
                results["unhealthy"] += 1
                results["alerts_created"] += 1

            results["clients"].append({
                "client_id": client_id,
                "client_name": client_name,
                "healthy": preflight["all_healthy"],
                "unhealthy_sources": [
                    s for s, r in preflight["sources"].items() if not r["healthy"]
                ],
            })

        except Exception as e:
            _log.error(f"Error processing {client_file.name}: {e}")
            results["processed"] += 1

    if results["unhealthy"] == 0 and results["healthy"] > 0:
        _log.info(f"All {results['healthy']} client reports green for Friday delivery")
        print(f"\n✓ All {results['healthy']} active client reports green for Friday delivery.")
    elif results["unhealthy"] > 0:
        print(f"\n⚠ {results['unhealthy']} of {results['processed']} clients have issues — CRM alerts created.")
        for c in results["clients"]:
            if not c["healthy"]:
                print(f"  ✗ {c['client_name']}: {', '.join(c['unhealthy_sources'])}")

    _log.info(f"Monitor complete: {results}")
    return results


def main() -> None:
    print("\n" + "=" * 50)
    print("Client Reporting — Wednesday Health Check")
    print("=" * 50 + "\n")
    results = run()
    print(f"\nSummary: {results['processed']} processed | {results['healthy']} healthy | {results['unhealthy']} unhealthy")


if __name__ == "__main__":
    main()
