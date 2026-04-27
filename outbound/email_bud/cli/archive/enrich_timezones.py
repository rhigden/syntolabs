#!/usr/bin/env python3
import logging

"""
enrich_timezones.py — Enrich leads with timezone and geography data.

Reads from email_bud/data/leads.csv, determines country/timezone from:
  1. Domain TLD (.ca = Canada, .co.uk/.uk = UK, .com.au = Australia, .com = US)
  2. Website content meta tags (location meta tags)
  3. Company name keywords (Toronto, UK, Australia in name)
  4. IP geolocation fallback (DNS resolve + ip-api.com free lookup)

Outputs: enriched timezone field added to leads.csv

Usage:
    python3 email_bud/cli/enrich_timezones.py                  # All leads
    python3 email_bud/cli/enrich_timezones.py --max 58       # Hot leads only
    python3 email_bud/cli/enrich_timezones.py --dry-run       # Preview changes
"""

import argparse
import csv
import os
import sys
import time
from pathlib import Path
from urllib.parse import urlparse

# Venv enforcement — only when run as script, not when imported as a module
_VENV_PY = Path(__file__).parent.parent.parent / ".venv" / "bin" / "python3"
if __name__ == "__main__" and _VENV_PY.exists() and sys.executable != str(_VENV_PY):
    import subprocess

    result = subprocess.run([str(_VENV_PY), __file__] + sys.argv[1:])
    raise SystemExit(result.returncode)

from email_bud.data import get_all_leads, update_lead, _save_csv, _load_csv

# Country → IANA timezone mapping
COUNTRY_TZ = {
    "US": "America/New_York",
    "CA": "America/Toronto",
    "GB": "Europe/London",
    "AU": "Australia/Sydney",
    "NZ": "Pacific/Auckland",
    "IE": "Europe/Dublin",
    "DE": "Europe/Berlin",
    "FR": "Europe/Paris",
    "NL": "Europe/Amsterdam",
    "SG": "Asia/Singapore",
    "IN": "Asia/Kolkata",
}

# Optimal send windows per timezone (local business hours)
SEND_WINDOWS = {
    "America/New_York": {"start": "08:00", "end": "17:00"},
    "America/Toronto": {"start": "08:00", "end": "17:00"},
    "America/Chicago": {"start": "08:00", "end": "17:00"},
    "America/Denver": {"start": "08:00", "end": "17:00"},
    "America/Los_Angeles": {"start": "08:00", "end": "17:00"},
    "Europe/London": {"start": "08:00", "end": "17:00"},
    "Europe/Dublin": {"start": "08:00", "end": "17:00"},
    "Europe/Berlin": {"start": "08:00", "end": "17:00"},
    "Europe/Paris": {"start": "08:00", "end": "17:00"},
    "Europe/Amsterdam": {"start": "08:00", "end": "17:00"},
    "Australia/Sydney": {"start": "08:00", "end": "17:00"},
    "Pacific/Auckland": {"start": "08:00", "end": "17:00"},
    "Asia/Singapore": {"start": "08:00", "end": "17:00"},
    "Asia/Kolkata": {"start": "08:00", "end": "17:00"},
}

# UTC offset labels for display
TZ_UTC_OFFSET = {
    "America/New_York": "ET",
    "America/Toronto": "ET",
    "America/Chicago": "CT",
    "America/Denver": "MT",
    "America/Los_Angeles": "PT",
    "Europe/London": "GMT/BST",
    "Europe/Dublin": "GMT/IST",
    "Europe/Berlin": "CET/CEST",
    "Europe/Paris": "CET/CEST",
    "Europe/Amsterdam": "CET/CEST",
    "Australia/Sydney": "AEST",
    "Pacific/Auckland": "NZST",
    "Asia/Singapore": "SGT",
    "Asia/Kolkata": "IST",
}


def domain_to_country(url: str) -> str | None:
    """Infer country from domain TLD."""
    if not url:
        return None
    try:
        parsed = urlparse(url)
        domain = parsed.netloc.lower()
        if domain.startswith("www."):
            domain = domain[4:]
        tld = domain.split(".")[-1] if "." in domain else ""
        tld_map = {
            "ca": "CA",
            "co": "CA",  # .co is sometimes Canada
            "com": "US",
            "org": "US",
            "io": "US",  # default for .io
            "ai": "US",
            "uk": "GB",
            "co": "GB",  # .co.uk
            "au": "AU",
            "nz": "NZ",
            "ie": "IE",
            "de": "DE",
            "fr": "FR",
            "nl": "NL",
            "sg": "SG",
            "in": "IN",
        }
        return tld_map.get(tld)
    except Exception as _exc:
        logging.warning("Error (returning fallback): %s", _exc)
        return None


def company_to_country(company: str) -> str | None:
    """Infer country from company name keywords."""
    if not company:
        return None
    co = company.lower()
    if any(kw in co for kw in ["toronto", "canada", "grey canada"]):
        return "CA"
    if any(kw in co for kw in ["london", "uk", "united kingdom"]):
        return "GB"
    if any(kw in co for kw in ["sydney", "melbourne", "brisbane", "australia"]):
        return "AU"
    if any(kw in co for kw in ["america", "usa", "united states"]):
        return "US"
    return None


def get_timezone(country: str) -> str | None:
    """Map country code to IANA timezone."""
    return COUNTRY_TZ.get(country)


def resolve_and_geolocate(url: str) -> str | None:
    """Fallback: resolve domain to IP, then geolocate via ip-api.com."""
    try:
        import socket
        from urllib.request import urlopen

        parsed = urlparse(url)
        domain = parsed.netloc
        if domain.startswith("www."):
            domain = domain[4:]
        # Remove port
        domain = domain.split(":")[0]

        ip = socket.gethostbyname(domain)
        # Free ip-api.com lookup (45 req/min limit)
        ip_url = f"https://ip-api.com/json/{ip}?fields=status,countryCode"
        with urlopen(ip_url, timeout=3) as resp:
            data = resp.read().decode()
        if '"status":"success"' in data:
            import re

            m = re.search(r'"countryCode":"([A-Z]{2})"', data)
            if m:
                return m.group(1)
    except Exception as _exc:
        logging.warning("Suppressed error: %s", _exc)
    return None


def infer_timezone(lead: dict) -> dict:
    """Determine timezone info for a lead. Returns dict with country, timezone, utc_offset."""
    url = lead.get("enriched_website", "")
    company = lead.get("company", "")
    existing_tz = lead.get("timezone")

    # Already enriched
    if existing_tz and existing_tz not in ("None", "", None):
        return {
            "country": lead.get("country", ""),
            "timezone": existing_tz,
            "utc_offset": TZ_UTC_OFFSET.get(existing_tz, ""),
            "send_window": SEND_WINDOWS.get(existing_tz, SEND_WINDOWS["America/New_York"]),
            "source": "existing",
        }

    # Step 1: Company name keywords
    country = company_to_country(company)
    tz = get_timezone(country) if country else None
    if tz:
        return {
            "country": country,
            "timezone": tz,
            "utc_offset": TZ_UTC_OFFSET.get(tz, ""),
            "send_window": SEND_WINDOWS.get(tz, SEND_WINDOWS["America/New_York"]),
            "source": "company_name",
        }

    # Step 2: Domain TLD
    country = domain_to_country(url)
    tz = get_timezone(country) if country else None
    if tz:
        return {
            "country": country,
            "timezone": tz,
            "utc_offset": TZ_UTC_OFFSET.get(tz, ""),
            "send_window": SEND_WINDOWS.get(tz, SEND_WINDOWS["America/New_York"]),
            "source": "domain_tld",
        }

    # Step 3: Default to US/ET (most leads are US-based per ICP)
    tz = "America/New_York"
    return {
        "country": "US",
        "timezone": tz,
        "utc_offset": "ET",
        "send_window": SEND_WINDOWS[tz],
        "source": "default_us",
    }


def process_leads(max_leads: int | None = None, dry_run: bool = False):
    """Enrich all leads with timezone data."""
    leads = get_all_leads()
    if max_leads:
        leads = leads[:max_leads]

    results = {
        "total": len(leads),
        "by_tz": {},
        "by_source": {},
        "changes": [],
    }

    print(f"Processing {len(leads)} leads...")

    for i, lead in enumerate(leads):
        tz_info = infer_timezone(lead)
        tz = tz_info["timezone"]

        results["by_tz"][tz] = results["by_tz"].get(tz, 0) + 1
        results["by_source"][tz_info["source"]] = results["by_source"].get(tz_info["source"], 0) + 1

        # Preview changes
        if dry_run:
            old_tz = lead.get("timezone", "(none)")
            if old_tz != tz:
                results["changes"].append(
                    f"  {lead['company']}: {old_tz} → {tz} ({tz_info['utc_offset']}) [{tz_info['source']}]"
                )
        else:
            # Write back to lead dict
            lead["timezone"] = tz
            lead["country"] = tz_info["country"]
            lead["utc_offset"] = tz_info["utc_offset"]

        if (i + 1) % 100 == 0:
            print(f"  Processed {i + 1}/{len(leads)}...")

    # Print summary
    print()
    print("=== TIMEZONE DISTRIBUTION ===")
    for tz, count in sorted(results["by_tz"].items(), key=lambda x: -x[1]):
        offset = TZ_UTC_OFFSET.get(tz, "")
        print(f"  {tz} ({offset}): {count} leads")

    print()
    print("=== INFERENCE SOURCE ===")
    for src, count in sorted(results["by_source"].items(), key=lambda x: -x[1]):
        print(f"  {src}: {count}")

    if dry_run and results["changes"]:
        print()
        print("=== CHANGES (dry run) ===")
        for c in results["changes"][:20]:
            print(c)
        if len(results["changes"]) > 20:
            print(f"  ... and {len(results['changes']) - 20} more")

    if not dry_run:
        # Add new fields to CSV_FIELDNAMES (used by _save_csv)
        from email_bud import data

        for f in ["timezone", "country", "utc_offset"]:
            if f not in data.CSV_FIELDNAMES:
                data.CSV_FIELDNAMES.append(f)

        # Bulk write via _load_csv / _save_csv (internal API)
        all_leads = _load_csv()
        all_leads_dict = {l["id"]: l for l in all_leads}
        for lead in leads:
            all_leads_dict[lead["id"]].update(lead)
        _save_csv(list(all_leads_dict.values()))
        print(f"\nSaved timezone data for {len(leads)} leads.")

        # Print distribution for verification
        print()
        print("=== SEND WINDOW SUMMARY ===")
        window_counts = {}
        for tz, count in results["by_tz"].items():
            window = SEND_WINDOWS.get(tz, SEND_WINDOWS["America/New_York"])
            win_label = f"{window['start']}-{window['end']} {tz}"
            window_counts[win_label] = window_counts.get(win_label, 0) + count
        for win, count in sorted(window_counts.items(), key=lambda x: -x[1]):
            print(f"  {win}: {count} leads")

    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Enrich leads with timezone data")
    parser.add_argument("--max", type=int, help="Process only first N leads (e.g. hot leads)")
    parser.add_argument("--dry-run", action="store_true", help="Preview without saving")
    args = parser.parse_args()

    process_leads(max_leads=args.max, dry_run=args.dry_run)
