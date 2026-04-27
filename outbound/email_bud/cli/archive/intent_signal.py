#!/usr/bin/env python3
"""
Intent Signal Scraper — ONE signal, ONE job board

Scrapes Indeed for job postings by enriched leads that mention signals
correlated with ops/CRM/marketing automation adoption:

    SIGNAL: "marketing operations" OR "hubspot" OR "salesforce" in a job posting
    → fires a signal-triggered sequence step (accelerated step 2 on detection)

This is scoped deliberately. We are testing ONE signal before expanding.
If signal-based leads reply at higher rate than schedule-based → expand.

Run: python3 scripts/intent_signal.py
Cron: Weekly (e.g. every Monday at 8am EDT)
"""

from pathlib import Path
from datetime import timezone, datetime, timedelta
import csv
import json
import re
import time
import random
import logging

import sys as _sys
from pathlib import Path as _Path
if __name__ == "__main__":
    _root = _Path(__file__).resolve().parent.parent.parent
    if str(_root) not in _sys.path:
        _sys.path.insert(0, str(_root))


from email_bud.data import _save_csv

def _now():
    return datetime.now(timezone.utc)

SCRIPT_DIR = Path(__file__).parent
LEADS_CSV = SCRIPT_DIR.parent / "data" / "leads.csv"
SIGNAL_LOG = SCRIPT_DIR.parent.parent.parent / "operations" / "sops" / "2-cold-email-sequence" / "intent_signals_log.jsonl"
SIGNAL_CACHE = SCRIPT_DIR.parent.parent.parent / "operations" / "sops" / "2-cold-email-sequence" / "intent_signals_cache.json"
INTENT_STEP = 2  # Signal-triggered leads jump to step 2

# Intent signals — correlated with need for ops/CRM/marketing automation tooling
INTENT_KEYWORDS = [
    "marketing operations", "marketing ops", "mops", "marketing operations manager",
    "hubspot", "salesforce", "crm", "marketing automation",
    "marketo", "pardot", "activecampaign", "klaviyo",
    "pipeline", "lead generation", "demand generation",
    "growth", "growth marketing", "performance marketing",
]

log = logging.getLogger(__name__)


def load_leads() -> list[dict]:
    """Load enriched leads with company domains."""
    with open(LEADS_CSV) as f:
        return list(csv.DictReader(f))


def load_signal_cache() -> dict[str, list[str]]:
    """Load previously seen job posting URLs per company."""
    if SIGNAL_CACHE.exists():
        try:
            return json.loads(SIGNAL_CACHE.read_text())
        except Exception as _exc:
            log.warning("Error (returning fallback): %s", _exc)
            return {}
    return {}


def save_signal_cache(cache: dict) -> None:
    """Save signal cache."""
    SIGNAL_CACHE.write_text(json.dumps(cache, indent=2))


def load_signal_log() -> list[dict]:
    """Load prior signal detections."""
    if SIGNAL_LOG.exists():
        try:
            return [json.loads(l) for l in SIGNAL_LOG.read_text().strip().splitlines()]
        except Exception as _exc:
            log.warning("Error (returning fallback): %s", _exc)
            return []
    return []


def detect_intent_signals(company_name: str, domain: str, seen_urls: list[str]) -> list[dict]:
    """Search Indeed for job postings mentioning intent keywords.

    Returns list of signal dicts: {keyword, url, title, company, detected_at}
    """
    signals = []

    if not domain:
        return signals

    # Indeed company career pages follow a predictable pattern
    # Try the company's Indeed page first
    company_slug = company_name.lower().replace(" ", "-").replace(".", "").replace(",", "")
    search_url = f"https://www.indeed.com/jobs?q={'+'.join(INTENT_KEYWORDS[:3])}&l={company_name}"

    headers = {
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.5",
    }

    try:
        import urllib.request
        req = urllib.request.Request(search_url, headers=headers)
        with urllib.request.urlopen(req, timeout=10) as resp:
            html = resp.read().decode("utf-8", errors="ignore")

        # Extract job titles and URLs
        job_cards = re.findall(r'<a[^>]+href="(/company/[^"?]+/jobs[^"]+)"[^>]*>([^<]+)<', html)
        new_urls = set()
        for href, title in job_cards[:10]:  # limit to first 10
            full_url = f"https://www.indeed.com{href}" if href.startswith("/") else href
            title_clean = re.sub(r'<[^>]+>', '', title).strip()
            if full_url not in seen_urls and full_url not in new_urls:
                new_urls.add(full_url)
                # Check if the title contains intent keywords
                title_lower = title_clean.lower()
                for kw in INTENT_KEYWORDS:
                    if kw.lower() in title_lower:
                        signals.append({
                            "keyword": kw,
                            "url": full_url,
                            "title": title_clean,
                            "company": company_name,
                            "detected_at": _now().isoformat(),
                        })
                        break  # one signal per posting is enough

    except Exception as e:
        log.debug(f"[INTENT] Indeed scrape error for {company_name}: {e}")

    # Also try direct company domain + /careers or /jobs
    for path in ["/careers", "/jobs", "/about/careers"]:
        if len(signals) >= 3:
            break
        careers_url = f"https://{domain}{path}"
        try:
            req = urllib.request.Request(careers_url, headers=headers)
            with urllib.request.urlopen(req, timeout=8) as resp:
                html = resp.read().decode("utf-8", errors="ignore")
            for kw in INTENT_KEYWORDS:
                if kw.lower() in html.lower():
                    signal_url = careers_url
                    if signal_url not in seen_urls:
                        title_match = re.search(r'<title>([^<]+)</title>', html, re.I)
                        title = title_match.group(1).strip() if title_match else careers_url
                        signals.append({
                            "keyword": kw,
                            "url": signal_url,
                            "title": title,
                            "company": company_name,
                            "detected_at": _now().isoformat(),
                        })
                        break
        except Exception as _exc:

            log.warning("Suppressed error: %s", _exc)
    # Rate limit to be respectful
    time.sleep(random.uniform(0.5, 1.5))

    return signals[:5]  # max 5 signals per company


def update_lead_to_signal_step(lead_id: str) -> bool:
    """Advance a lead to step 2 (or current step + 1) when signal is detected."""
    with open(LEADS_CSV) as f:
        rows = list(csv.DictReader(f))

    updated = False
    for row in rows:
        if str(row.get("id")) == str(lead_id):
            current_step = int(row.get("email_sequence_step", 0) or 0)
            # Only advance if they're not already past step 2
            if current_step <= INTENT_STEP:
                new_step = INTENT_STEP
                row["email_sequence_step"] = str(new_step)
                row["signal_triggered_at"] = _now().isoformat()
                row["signal_source"] = "intent_scraper"
                updated = True
                log.info(f"[INTENT] Lead {lead_id} ({row.get('company', '')}) advanced to step {new_step} on signal")
            break

    if updated:
        _save_csv(rows)

    return updated


def run():
    print(f"[Intent Signal] Running — {_now().strftime('%Y-%m-%d %H:%M UTC')}")
    print(f"[Intent Signal] Signal keywords: {INTENT_KEYWORDS[:5]}...")

    leads = load_leads()
    cache = load_signal_cache()
    signal_log = load_signal_log()

    # Filter to ICP leads who haven't been signal-triggered yet
    candidates = [
        l for l in leads
        if l.get("enriched_success") == "true"
        and l.get("pipeline_stage", "").lower() not in ("closed_lost", "closed_won")
        and l.get("email_sequence_step", "0") not in ("-1",)
        and not l.get("signal_triggered_at", "")
        and l.get("company_website", "") or l.get("domain", "")
    ]
    print(f"[Intent Signal] Scanning {len(candidates)} ICP leads for signals")

    new_signals = []
    checked = 0

    for lead in candidates[:50]:  # limit to 50 per run to avoid rate limiting
        company = lead.get("company", "")
        domain = lead.get("company_website", "") or lead.get("domain", "")
        if not domain:
            continue

        # Strip protocol for domain
        domain = re.sub(r"^https?://", "", domain).strip("/")
        lead_id = str(lead.get("id", ""))

        seen_urls = cache.get(lead_id, [])
        detected = detect_intent_signals(company, domain, seen_urls)

        if detected:
            print(f"[INTENT] Signal found: {company} — {[d['keyword'] for d in detected]}")
            for sig in detected:
                sig["lead_id"] = lead_id
                new_signals.append(sig)
                # Log to JSONL
                with open(SIGNAL_LOG, "a") as f:
                    f.write(json.dumps(sig) + "\n")

            # Advance lead to signal-triggered step
            if update_lead_to_signal_step(lead_id):
                # Update cache with seen URLs
                seen_urls += [s["url"] for s in detected]
                cache[lead_id] = list(set(seen_urls))

            checked += 1

        # Check a random sample of non-signals too (to measure false negative rate)
        elif random.random() < 0.05:  # 5% sample
            checked += 1

    save_signal_cache(cache)

    print(f"\n[Intent Signal] Done — found {len(new_signals)} new signals across {checked} companies checked")
    print(f"[Intent Signal] Leads advanced to step {INTENT_STEP}: {[s['lead_id'] for s in new_signals]}")

    # Summary stats
    total_signals = len(signal_log) + len(new_signals)
    companies_triggered = len(set([s["lead_id"] for s in signal_log] + [s["lead_id"] for s in new_signals]))
    print(f"[Intent Signal] Total signals to date: {total_signals} | Companies triggered: {companies_triggered}")

    return {
        "new_signals": len(new_signals),
        "companies_checked": checked,
        "total_signals": total_signals,
        "companies_triggered": companies_triggered,
    }


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    run()
