#!/usr/bin/env python3
import logging

"""
Lead enrichment using crawl4ai.
Clean company descriptions from og:description / meta description / title.
"""

import asyncio
import csv
import re
import signal
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional

from crawl4ai import AsyncWebCrawler, BrowserConfig, CrawlerRunConfig

import sys as _sys
from pathlib import Path as _Path

if __name__ == "__main__":
    _root = _Path(__file__).resolve().parent.parent.parent
    if str(_root) not in _sys.path:
        _sys.path.insert(0, str(_root))


CSV_PATH = Path(__file__).parent.parent / "data/leads.csv"


# Graceful shutdown support
_shutdown_requested = False


def _handle_shutdown(signum, frame):
    """Set shutdown flag on SIGTERM/SIGINT for clean batch exit."""
    global _shutdown_requested
    _shutdown_requested = True


signal.signal(signal.SIGTERM, _handle_shutdown)
signal.signal(signal.SIGINT, _handle_shutdown)


def get_domain_from_email(email: str) -> Optional[str]:
    if "@" not in email:
        return None
    domain = email.split("@")[1]
    if "." not in domain:
        return None
    return domain


def guess_domain_from_company(company: str) -> str:
    clean = company.lower().replace(" ", "").replace("-", "")
    for tld in ["com", "io", "co", "ai", "agency", "us", "studio"]:
        return f"{clean}.{tld}"
    return f"{clean}.com"


def get_best_url(company: str, email: str) -> str:
    domain = get_domain_from_email(email)
    if domain:
        return f"https://www.{domain}" if not domain.startswith("www.") else f"https://{domain}"
    return f"https://www.{guess_domain_from_company(company)}"


AGENCY_KEYWORDS = [
    "marketing agency",
    "digital marketing agency",
    "growth agency",
    "lead generation agency",
    "lead gen agency",
    "demand generation",
    "b2b marketing",
    "performance marketing",
    "advertising agency",
    "creative agency",
    "media agency",
    "branding agency",
    "seo agency",
    "ppc agency",
    "social media agency",
    "content agency",
    "outbound agency",
    "digital agency",
    "\bagency\b",
]


def is_agency(text: str, company_name: str = "") -> bool:
    t = text.lower()
    if any(kw in t for kw in AGENCY_KEYWORDS):
        return True
    if company_name and "agency" in company_name.lower():
        return True
    return False


SERVICE_PATTERNS = {
    "seo": [r"\bseo\b", r"search engine optimization", r"search engine marketing"],
    "ppc": [
        r"\bppc\b",
        r"google ads",
        r"paid search",
        r"paid media",
        r"google shopping",
    ],
    "social": [
        r"social media",
        r"instagram",
        r"linkedin ads",
        r"facebook ads",
        r"twitter ads",
        r"tiktok",
    ],
    "content": [
        r"content marketing",
        r"content creation",
        r"content strategy",
        r"\bcopywriting\b",
    ],
    "email": [r"email marketing", r"email automation", r"email campaigns"],
    "web": [
        r"web design",
        r"web development",
        r"website design",
        r"website development",
    ],
    "analytics": [
        r"marketing analytics",
        r"data analytics",
        r"attribution",
        r"data visualization",
    ],
    "video": [r"video production", r"video marketing", r"animation"],
    "influencer": [r"influencer marketing", r"creator economy"],
    "branding": [r"branding", r"brand strategy", r"brand identity", r"rebrand"],
    "strategy": [r"marketing strategy", r"go-to-market", r"\bgtm\b", r"growth strategy"],
}


def extract_services(text: str) -> list[str]:
    """Extract service categories and the matched phrase from website text."""
    services = []
    t = text.lower()
    for svc, patterns in SERVICE_PATTERNS.items():
        for pat in patterns:
            m = re.search(pat, t)
            if m:
                # Use the actual matched text, not the service key
                matched_phrase = m.group(0).strip()
                # Skip if the match is just the company name (2-3 char lower-case match)
                if len(matched_phrase) <= 3 and matched_phrase.islower():
                    continue
                services.append(matched_phrase)
                break
    return services


def parse_team_size(text: str) -> int:
    patterns = [
        r"(\d+)\+?\s*(?:team members|employees|people|staff)",
        r"we are (\d+)",
        r"(\d+)\s*person",
        r"team of (\d+)",
        r"(\d+)-(\d+) employees",
        r"(\d{1,3})\s*people",
    ]
    matches = []
    for pat in patterns:
        for m in re.finditer(pat, text.lower()):
            try:
                vals = [int(g) for g in m.groups() if g]
                matches.extend(vals)
            except (ValueError, TypeError):
                pass
    if matches:
        return max(matches)
    return 0


async def _extract_for_lead(crawler: AsyncWebCrawler, company: str, email: str) -> dict:
    """Extract metadata for a single lead using the shared crawler."""
    from bs4 import BeautifulSoup

    url = get_best_url(company, email)
    fallback_url = f"https://www.{guess_domain_from_company(company)}"

    result = {
        "enriched_website": url,
        "enriched_description": "",
        "enriched_team_size": "0",
        "enriched_is_agency": "false",
        "enriched_services": "",
        "enriched_success": "false",
        "enriched_error": "",
    }

    crawler_config = CrawlerRunConfig(page_timeout=30000)

    try:
        crawl_result = await crawler.arun(url, config=crawler_config)
    except Exception as e:
        result["enriched_error"] = str(e)[:80]
        try:
            crawl_result = await crawler.arun(fallback_url, config=crawler_config)
        except Exception as _exc:
            logging.warning("Error (returning fallback): %s", _exc)
            return result
    else:
        pass

    if not crawl_result.success:
        result["enriched_error"] = "crawl failed"
        try:
            crawl_result = await crawler.arun(fallback_url, config=crawler_config)
        except Exception as _exc:
            logging.warning("Error (returning fallback): %s", _exc)
            return result

    if not crawl_result.success:
        return result

    actual = crawl_result.url.rstrip("/") if crawl_result.url else url
    result["enriched_website"] = actual

    soup = BeautifulSoup(crawl_result.html, "html.parser")

    title_tag = soup.find("title")
    title = title_tag.string.strip() if title_tag and title_tag.string else ""

    desc_tag = (
        soup.find("meta", property="og:description")
        or soup.find("meta", attrs={"name": "description"})
        or soup.find("meta", attrs={"name": "twitter:description"})
    )
    desc = str(desc_tag["content"]).strip() if desc_tag and desc_tag.get("content") else ""

    h1_tag = soup.find("h1")
    h1 = h1_tag.get_text(" ").strip() if h1_tag else ""

    hero_tag = soup.find("meta", property="og:title")
    hero = str(hero_tag["content"]).strip() if hero_tag and hero_tag.get("content") else ""

    combined = " | ".join(x for x in [title, desc, h1, hero] if x)
    # Truncate to prevent bloated CSV cells — 600 chars retains full signal
    result["enriched_description"] = combined[:600]

    result["enriched_is_agency"] = str(is_agency(combined, company)).lower()
    result["enriched_services"] = ",".join(extract_services(combined))

    team = parse_team_size(combined)
    if team > 0:
        result["enriched_team_size"] = str(team)

    result["enriched_success"] = "true"
    return result


async def crawl_all(unenriched: list[dict]) -> list[dict]:
    """Crawl all unenriched leads using a shared AsyncWebCrawler with domain rate limiting."""
    browser_config = BrowserConfig(
        headless=True,
        user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    )
    # Domain-based rate limiting: max 5 concurrent crawls per domain, 10 global
    domain_semaphores: dict[str, asyncio.Semaphore] = {}
    global_semaphore = asyncio.Semaphore(10)

    def domain_for(lead: dict) -> str:
        email = lead.get("email", "")
        company = lead.get("company", "")
        domain = get_domain_from_email(email)
        if domain:
            return domain
        return guess_domain_from_company(company)

    async def rate_limited_extract(crawler: AsyncWebCrawler, lead: dict) -> dict:
        domain = domain_for(lead)
        if domain not in domain_semaphores:
            domain_semaphores[domain] = asyncio.Semaphore(5)
        sem = domain_semaphores[domain]
        async with sem:
            async with global_semaphore:
                return await _extract_for_lead(
                    crawler, lead.get("company", ""), lead.get("email", "")
                )

    async with AsyncWebCrawler(config=browser_config) as crawler:
        tasks = [rate_limited_extract(crawler, l) for l in unenriched]
        return await asyncio.gather(*tasks, return_exceptions=True)


def enrich_leads(max_leads: int = 10, preview: bool = False):
    print(f"Loading leads from {CSV_PATH}...")

    with open(CSV_PATH, "r") as f:
        leads = list(csv.DictReader(f))

    print(f"Found {len(leads)} leads")

    unenriched = [l for l in leads if l.get("enriched_success", "").lower() != "true"][:max_leads]
    already_done = [l for l in leads if l.get("enriched_success", "").lower() == "true"]
    print(f"Already enriched: {len(already_done)}")
    print(f"Will enrich: {len(unenriched)}")

    if preview:
        for lead in unenriched:
            url = get_best_url(lead.get("company", ""), lead.get("email", ""))
            print(f"  {lead.get('company')}: {url}")
        return unenriched

    results = asyncio.run(crawl_all(unenriched))

    for i, (lead, info) in enumerate(zip(unenriched, results)):
        if isinstance(info, Exception):
            info = {
                "enriched_website": "",
                "enriched_description": "",
                "enriched_team_size": "0",
                "enriched_is_agency": "false",
                "enriched_services": "",
                "enriched_success": "false",
                "enriched_error": str(info)[:80],
            }

        lead["enriched_website"] = info["enriched_website"]
        lead["enriched_description"] = info["enriched_description"]
        lead["enriched_team_size"] = info["enriched_team_size"]
        lead["enriched_is_agency"] = info["enriched_is_agency"]
        lead["enriched_services"] = info["enriched_services"]
        lead["enriched_success"] = info["enriched_success"]
        lead["enriched_error"] = info["enriched_error"]
        lead["enriched_at"] = datetime.now().isoformat()

        status = (
            "OK" if info["enriched_success"] == "true" else f"FAIL: {info['enriched_error'][:40]}"
        )
        agency = "AGENCY" if info["enriched_is_agency"] == "true" else ""
        print(f"[{i + 1}/{len(unenriched)}] {lead.get('company', '')}: {status} {agency}")

    # Preserve all columns, including any added by other processes (e.g. enriched_success)
    if not leads:
        return unenriched
    known_extra = ["enriched_success", "enriched_error", "enriched_at"]
    existing_fields = set(leads[0].keys())
    extra_fields = [f for f in known_extra if f not in existing_fields]
    all_fields = list(leads[0].keys()) + extra_fields

    with open(CSV_PATH, "w", newline="") as f:
        writer = csv.DictWriter(
            f, fieldnames=all_fields, extrasaction="ignore", quoting=csv.QUOTE_ALL
        )
        writer.writeheader()
        writer.writerows(leads)

    print(f"\nSaved {len(unenriched)} leads")

    stats = {
        "total": len(leads),
        "enriched": sum(1 for l in leads if l.get("enriched_success", "").lower() == "true"),
        "agencies": sum(1 for l in leads if l.get("enriched_is_agency", "").lower() == "true"),
        "failed": sum(1 for l in leads if l.get("enriched_error", "")),
    }
    print(
        f"Stats: {stats['enriched']}/{stats['total']} enriched, {stats['agencies']} agencies, {stats['failed']} failed"
    )

    return unenriched


def main():
    import argparse

    parser = argparse.ArgumentParser(description="Enrich leads with company data")
    parser.add_argument("--max", type=int, default=910, help="Max leads to enrich")
    parser.add_argument("--preview", action="store_true", help="Preview URLs only")
    args = parser.parse_args()

    enrich_leads(args.max, args.preview)


if __name__ == "__main__":
    main()
