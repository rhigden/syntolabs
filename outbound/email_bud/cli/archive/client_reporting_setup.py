#!/usr/bin/env python3
"""
client_reporting_setup.py — Syntolabs Module 4: Interactive Client Setup

Walks through the 4-step client onboarding for the Client Reporting module:
  Step 1 — Connect Data Sources
  Step 2 — Configure Report Template
  Step 3 — Test Delivery
  Step 4 — Activate

Usage:
    python3 scripts/client_reporting_setup.py --client-id 123
    python3 scripts/client_reporting_setup.py --client-id 123 --step 1
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

# Ensure we can import from email_bud
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from dotenv import load_dotenv

load_dotenv()

from email_bud.send import send_email
from email_bud.crm_tasks import create_task

# ── Logging ────────────────────────────────────────────────────────────────────

LOG_DIR = Path(__file__).parent.parent / "ops" / "client-reporting" / "logs"
LOG_DIR.mkdir(parents=True, exist_ok=True)
_log = logging.getLogger("client_reporting_setup")
_log.setLevel(logging.INFO)
if not _log.handlers:
    _handler = logging.FileHandler(LOG_DIR / "client_reporting_setup.log")
    _handler.setFormatter(
        logging.Formatter("%(asctime)s [%(levelname)s] %(message)s")
    )
    _log.addHandler(_handler)
    _log.addHandler(logging.StreamHandler())

# ── Paths ──────────────────────────────────────────────────────────────────────

BASE_DIR = Path(__file__).parent.parent / "ops" / "client-reporting"
CLIENTS_DIR = BASE_DIR / "clients"
TEMPLATES_DIR = BASE_DIR / "templates"
CLIENTS_DIR.mkdir(parents=True, exist_ok=True)
TEMPLATES_DIR.mkdir(parents=True, exist_ok=True)


# ── Mock validators ────────────────────────────────────────────────────────────

def _validate_ga4(property_id: str) -> bool:
    """Validate GA4 property ID by making a test API call (mocked)."""
    if not property_id or len(property_id) < 5:
        return False
    # In production: call GA4 Data API with property_id
    # For now: accept any non-empty string that looks like a GA4 ID
    return property_id.replace("-", "").isdigit() or len(property_id) >= 6


def _validate_meta(account_id: str) -> bool:
    """Validate Meta Ads account ID (mocked)."""
    if not account_id:
        return False
    # Format: act_XXXXXXXXXX or XXXXXXXXXX
    return account_id.startswith("act_") or account_id.isdigit()


def _validate_linkedin(account_id: str) -> bool:
    """Validate LinkedIn Campaign Manager account ID (mocked)."""
    if not account_id:
        return False
    # LinkedIn account IDs are numeric
    return account_id.isdigit() and len(account_id) >= 6


def _validate_gsc(property_url: str) -> bool:
    """Validate Google Search Console property URL (mocked)."""
    if not property_url:
        return False
    return property_url.startswith("http://") or property_url.startswith("https://")


def _validate_email_platform(platform: str) -> bool:
    """Validate email platform name (mocked)."""
    valid = {"mailchimp", "convertkit", "hubspot", "activecampaign", "kajabi", "sendgrid"}
    return platform.lower().strip() in valid


# ── Step 1: Connect Data Sources ─────────────────────────────────────────────

def step1_connect_sources(client_id: str) -> dict:
    """Prompt for and validate all data source credentials."""
    print("\n" + "=" * 60)
    print("STEP 1 — Connect Data Sources")
    print("=" * 60)
    print("\nEnter credentials for each platform.")
    print("Validator expects non-empty / correctly-formatted values.\n")

    sources = {}

    # GA4
    while True:
        prop_id = input("  GA4 Property ID (e.g. 123456789): ").strip()
        if not prop_id:
            print("  Skipping GA4 (optional).")
            sources["ga4"] = {"property_id": "", "validated": False}
            break
        if _validate_ga4(prop_id):
            sources["ga4"] = {"property_id": prop_id, "validated": True}
            print(f"  ✓ GA4 validated (property: {prop_id})")
            break
        print("  ✗ Invalid GA4 Property ID. Try again or leave blank to skip.")

    # Meta Ads
    while True:
        account_id = input("  Meta Ads Account ID (e.g. act_123456789): ").strip()
        if not account_id:
            print("  Skipping Meta Ads (optional).")
            sources["meta_ads"] = {"account_id": "", "validated": False}
            break
        if _validate_meta(account_id):
            sources["meta_ads"] = {"account_id": account_id, "validated": True}
            print(f"  ✓ Meta Ads validated (account: {account_id})")
            break
        print("  ✗ Invalid Meta Ads Account ID. Try again or leave blank to skip.")

    # LinkedIn Ads
    while True:
        account_id = input("  LinkedIn Campaign Manager Account ID (numeric): ").strip()
        if not account_id:
            print("  Skipping LinkedIn Ads (optional).")
            sources["linkedin_ads"] = {"account_id": "", "validated": False}
            break
        if _validate_linkedin(account_id):
            sources["linkedin_ads"] = {"account_id": account_id, "validated": True}
            print(f"  ✓ LinkedIn Ads validated (account: {account_id})")
            break
        print("  ✗ Invalid LinkedIn Account ID (must be numeric, 6+ digits). Try again or leave blank.")

    # GSC
    while True:
        prop_url = input("  GSC Property URL (e.g. https://example.com): ").strip()
        if not prop_url:
            print("  Skipping GSC (optional).")
            sources["gsc"] = {"property_url": "", "validated": False}
            break
        if _validate_gsc(prop_url):
            sources["gsc"] = {"property_url": prop_url, "validated": True}
            print(f"  ✓ GSC validated (property: {prop_url})")
            break
        print("  ✗ Invalid GSC URL. Must start with http:// or https://. Try again or leave blank.")

    # Email platform
    while True:
        platform = input("  Email platform (mailchimp, hubspot, convertkit, etc.): ").strip()
        if not platform:
            print("  Skipping email platform (optional).")
            sources["email"] = {"platform": "", "validated": False}
            break
        if _validate_email_platform(platform):
            sources["email"] = {"platform": platform.lower(), "validated": True}
            print(f"  ✓ Email platform validated ({platform})")
            break
        print("  ✗ Unknown platform. Options: mailchimp, hubspot, convertkit, activecampaign, kajabi, sendgrid. Or leave blank.")

    return sources


# ── Step 2: Configure Template ────────────────────────────────────────────────

def step2_configure_template(client_id: str, sources: dict) -> dict:
    """Map data source fields to report sections."""
    print("\n" + "=" * 60)
    print("STEP 2 — Configure Report Template")
    print("=" * 60)

    sections = [
        "Executive Summary",
        "Lead Flow",
        "Campaign Performance",
        "Website Performance",
        "Search Performance",
        "Recommendations",
    ]

    # Default field mappings per section
    default_mappings = {
        "Executive Summary": {
            "ga4": ["sessions", "users", "bounce_rate"],
            "meta_ads": ["spend", "impressions", "clicks", "roas"],
            "linkedin_ads": ["spend", "impressions", "clicks"],
            "gsc": ["clicks", "impressions"],
        },
        "Lead Flow": {
            "crm": ["new_leads", "mqls", "sqls", "pipeline_value"],
            "email": ["open_rate", "click_rate"],
        },
        "Campaign Performance": {
            "meta_ads": ["campaign_name", "spend", "impressions", "clicks", "ctr", "cpc", "conversions", "roas"],
            "linkedin_ads": ["campaign_name", "spend", "impressions", "clicks", "ctr", "cpc", "conversions"],
        },
        "Website Performance": {
            "ga4": ["sessions", "users", "bounce_rate", "top_pages", "traffic_sources", "goal_completions"],
        },
        "Search Performance": {
            "gsc": ["clicks", "impressions", "ctr", "avg_position", "top_queries", "top_pages"],
        },
        "Recommendations": {
            # Synthesized from all sources — no direct data source
            "synthetic": ["recommendation_1", "recommendation_2", "recommendation_3"],
        },
    }

    mappings = {}
    for section in sections:
        fields = default_mappings.get(section, {})
        # Only include sources that were connected
        filtered = {
            src: flds for src, flds in fields.items()
            if src in sources and sources[src].get("validated")
        }
        mappings[section] = filtered

    print("\nField mappings configured:")
    for section, srcs in mappings.items():
        print(f"  [{section}]")
        for src, flds in srcs.items():
            print(f"    {src}: {', '.join(flds)}")

    return mappings


# ── Step 3: Test Delivery ─────────────────────────────────────────────────────

def step3_test_delivery(client_name: str, contact_email: str) -> dict:
    """Send a test report and collect delivery config."""
    print("\n" + "=" * 60)
    print("STEP 3 — Test Delivery")
    print("=" * 60)

    # Recipients
    recipients_input = input(
        "  Comma-separated recipient emails (press Enter for just the client): "
    ).strip()
    if recipients_input:
        recipients = [e.strip() for e in recipients_input.split(",") if e.strip()]
    else:
        recipients = [contact_email] if contact_email else []

    if not recipients:
        print("  ✗ No recipients provided. Cannot send test report.")
        return {"send_time": "09:00", "timezone": "America/New_York", "format": "pdf", "recipients": [], "test_sent": False}

    # Send time
    send_time = input("  Send time [09:00]: ").strip() or "09:00"

    # Timezone
    timezone_val = input("  Timezone [America/New_York]: ").strip() or "America/New_York"

    # Format
    fmt = input("  Format [pdf]: ").strip() or "pdf"

    # Send a test report
    test_date = datetime.now().strftime("%B %d, %Y")
    test_body = _build_test_email_body(client_name, test_date)

    print(f"\n  Sending test report to {recipients}...")
    try:
        send_email(
            to=recipients[0],
            subject=f"[TEST] {client_name} Weekly Report — {test_date}",
            body=test_body,
            idempotency_key=f"test-{uuid.uuid4()}",
        )
        print(f"  ✓ Test email sent to {recipients[0]}")
        if len(recipients) > 1:
            for r in recipients[1:]:
                send_email(
                    to=r,
                    subject=f"[TEST] {client_name} Weekly Report — {test_date}",
                    body=test_body,
                    idempotency_key=f"test-{uuid.uuid4()}",
                )
                print(f"  ✓ Test email sent to {r}")
        test_sent = True
    except Exception as e:
        print(f"  ✗ Failed to send test email: {e}")
        test_sent = False

    return {
        "send_time": send_time,
        "timezone": timezone_val,
        "format": fmt,
        "recipients": recipients,
        "test_sent": test_sent,
    }


def _build_test_email_body(client_name: str, date: str) -> str:
    return f"""{client_name} Weekly Report — {date} [TEST]

Hi {client_name},

This is a test of your weekly report delivery system.

Your report is configured and will be delivered every Friday morning.

─────────────────────────────────────────
EXECUTIVE SUMMARY  (Test Data)
─────────────────────────────────────────
• Meta Ads: $2,400 spend | 45,000 impressions | 820 clicks | 3.2x ROAS
• LinkedIn Ads: $1,100 spend | 28,000 impressions | 410 clicks | 2.8x ROAS
• GA4: 3,200 sessions | 2,100 users | 58% bounce rate
• GSC: 1,800 clicks | 42,000 impressions | 4.3% CTR

─────────────────────────────────────────
RECOMMENDATIONS  (Test — to be finalized weekly)
─────────────────────────────────────────
1. Pause Meta campaign "Retargeting — Cold Audiences" — CPC $47, 0 conversions.
2. Increase budget on "Interest Targeting — Lead Gen" by 20% — ROAS 4.2x.
3. Update meta description for [top GSC query] to improve CTR.

─────────────────────────────────────────
[Download PDF version — coming soon]
[Reply to unsubscribe]
"""


# ── Step 4: Activate ─────────────────────────────────────────────────────────

def step4_activate(client_id: str, client_name: str, contact_email: str) -> None:
    """Enable weekly cron delivery and create CRM task."""
    print("\n" + "=" * 60)
    print("STEP 4 — Activate")
    print("=" * 60)

    cron_note = (
        f"# Weekly cron for {client_name} (Client ID: {client_id})\n"
        f"# Run every Friday at 09:00 AM (America/New_York)\n"
        f"# python3 scripts/client_report_delivery.py --client-id {client_id}\n\n"
        f"# Monitor every Wednesday:\n"
        f"# python3 scripts/client_report_monitor.py\n"
    )
    print(f"\n  Cron delivery is managed via the delivery script:")
    print(f"  python3 scripts/client_report_delivery.py --client-id {client_id}")
    print(f"\n  To add a cron job (run this on your server):")
    print(f"  echo '0 9 * * fri cd ~/Desktop/system && .venv/bin/python3 scripts/client_report_delivery.py --client-id {client_id}' >> /tmp/crontab")
    print(f"\n  Weekly monitor (every Wednesday):")
    print(f"  python3 scripts/client_report_monitor.py")
    print(f"\n  ✓ Setup complete for {client_name}!")

    # Create CRM task
    create_task(
        task_type="PIPELINE_ALERT",
        lead_id=client_id,
        email=contact_email,
        name=client_name,
        note=f"Module 4 Client Reporting setup complete for {client_name}. "
             f"First report expected this Friday.",
    )


# ── Main ──────────────────────────────────────────────────────────────────────

def run(args: argparse.Namespace) -> dict:
    client_id = args.client_id
    step = getattr(args, "step", None)  # None means all steps

    config_path = CLIENTS_DIR / f"{client_id}.json"
    template_path = TEMPLATES_DIR / f"{client_id}.json"

    # Load existing config if it exists
    if config_path.exists():
        with open(config_path) as f:
            config = json.load(f)
        _log.info(f"Loaded existing config for client {client_id}")
    else:
        config = None

    # Client basics
    if step is None or step == 1:
        client_name = input("Client Name: ").strip() if not config else config.get("client_name", "")
        if not client_name and config:
            client_name = config.get("client_name", "")
        if not client_name:
            client_name = input("Client Name: ").strip()
        contact_email = input("Contact Email: ").strip() if not config else config.get("contact_email", "")
        if not contact_email and config:
            contact_email = config.get("contact_email", "")
        if not contact_email:
            contact_email = input("Contact Email: ").strip()

    results = {}

    # Step 1
    if step is None or step == 1:
        sources = step1_connect_sources(client_id)
        results["step1"] = sources
        # Merge with existing
        existing = json.loads(config_path.read_text()) if config_path.exists() else {}
        existing.setdefault("client_id", client_id)
        existing.setdefault("client_name", client_name if "client_name" in dir() else "")
        existing.setdefault("contact_email", contact_email if "contact_email" in dir() else "")
        existing.setdefault("data_sources", sources)
        existing.setdefault("created_at", datetime.now(timezone.utc).isoformat())
        config_path.write_text(json.dumps(existing, indent=2))
        _log.info(f"Step 1 complete for client {client_id}")

    # Step 2
    if step is None or step == 2:
        if config_path.exists():
            cfg = json.loads(config_path.read_text())
            sources = cfg.get("data_sources", {})
        else:
            sources = results.get("step1", {})
        mappings = step2_configure_template(client_id, sources)
        template_config = {
            "client_id": client_id,
            "sections": list(mappings.keys()),
            "field_mappings": mappings,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        template_path.write_text(json.dumps(template_config, indent=2))
        _log.info(f"Step 2 complete for client {client_id}")
        results["step2"] = mappings

    # Step 3
    if step is None or step == 3:
        if config_path.exists():
            cfg = json.loads(config_path.read_text())
            client_name = cfg.get("client_name", "Client")
            contact_email = cfg.get("contact_email", "")
        else:
            client_name = client_name if "client_name" in dir() else "Client"
            contact_email = contact_email if "contact_email" in dir() else ""
        delivery = step3_test_delivery(client_name, contact_email)
        results["step3"] = delivery
        if config_path.exists():
            cfg = json.loads(config_path.read_text())
            cfg["report_config"] = {
                "send_day": "friday",
                "send_time": delivery["send_time"],
                "timezone": delivery["timezone"],
                "format": delivery["format"],
                "recipients": delivery["recipients"],
            }
            cfg["status"] = "active" if delivery["test_sent"] else "incomplete"
            config_path.write_text(json.dumps(cfg, indent=2))

    # Step 4
    if step is None or step == 4:
        if config_path.exists():
            cfg = json.loads(config_path.read_text())
            client_name = cfg.get("client_name", "Client")
            contact_email = cfg.get("contact_email", "")
        else:
            client_name = client_name if "client_name" in dir() else "Client"
            contact_email = contact_email if "contact_email" in dir() else ""
        step4_activate(client_id, client_name, contact_email)
        results["step4"] = {"status": "activated"}
        if config_path.exists():
            cfg = json.loads(config_path.read_text())
            cfg["status"] = "active"
            config_path.write_text(json.dumps(cfg, indent=2))
        _log.info(f"Step 4 complete for client {client_id}")

    _log.info(f"Setup complete for client {client_id}: {results}")
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description="Syntolabs Client Reporting Setup")
    parser.add_argument("--client-id", required=True, help="Unique client identifier")
    parser.add_argument("--step", type=int, choices=[1, 2, 3, 4], help="Run a specific step only")
    args = parser.parse_args()

    results = run(args)
    step_str = f" step {args.step}" if getattr(args, "step", None) else " all steps"
    print(f"\n✓ Setup{step_str} complete. Config saved to ops/client-reporting/clients/{args.client_id}.json")


if __name__ == "__main__":
    main()
