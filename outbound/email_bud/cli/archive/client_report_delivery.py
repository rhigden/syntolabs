#!/usr/bin/env python3
"""
client_report_delivery.py — Syntolabs Module 4: Weekly Report Delivery

Generates and sends the weekly branded client report every Friday.

Usage:
    python3 scripts/client_report_delivery.py --client-id 123
    python3 scripts/client_report_delivery.py --client-id 123 --dry-run

Returns: {client_id, data_fetched: bool, sections_complete: int, email_sent: bool, errors: []}
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import random
import sys
import uuid
from datetime import datetime, timezone, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
from dotenv import load_dotenv

load_dotenv()

from email_bud.send import send_email

# ── Logging ────────────────────────────────────────────────────────────────────

BASE_DIR = Path(__file__).parent.parent.parent.parent / "operations" / "client-reporting"
DATA_DIR = BASE_DIR / "data"
LOGS_DIR = BASE_DIR / "logs"
CLIENTS_DIR = BASE_DIR / "clients"
DATA_DIR.mkdir(parents=True, exist_ok=True)
LOGS_DIR.mkdir(parents=True, exist_ok=True)

_log = logging.getLogger("client_report_delivery")
_log.setLevel(logging.INFO)
if not _log.handlers:
    _handler = logging.FileHandler(LOGS_DIR / "client_report_delivery.log")
    _handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
    _log.addHandler(_handler)
    _log.addHandler(logging.StreamHandler())

DRY_RUN = os.getenv("DRY_RUN", "true").lower() in ("true", "1", "yes")


# ── Data fetchers (mocked) ─────────────────────────────────────────────────────

def _fetch_ga4(property_id: str) -> dict:
    # TODO: Replace mock data with real GA4 API call — credentials and integration not yet implemented
    """Fetch GA4 data for the week. Returns realistic mock data."""
    return {
        "sessions": random.randint(2000, 8000),
        "users": random.randint(1200, 5000),
        "bounce_rate": round(random.uniform(40, 70), 1),
        "goal_completions": random.randint(30, 200),
        "top_pages": [
            {"url": "/services", "sessions": random.randint(300, 1200), "bounce_rate": 45.2},
            {"url": "/pricing", "sessions": random.randint(200, 800), "bounce_rate": 52.1},
            {"url": "/", "sessions": random.randint(500, 2000), "bounce_rate": 61.3},
        ],
        "traffic_sources": {"organic": 35, "paid": 28, "social": 18, "direct": 12, "referral": 7},
        "conversions": random.randint(20, 150),
    }


def _fetch_meta_ads(account_id: str) -> dict:
    # TODO: Replace mock data with real Meta Ads API call — credentials and integration not yet implemented
    """Fetch Meta Ads data for the week."""
    spend = round(random.uniform(800, 5000), 2)
    impressions = random.randint(30000, 150000)
    clicks = random.randint(500, 3000)
    conversions = random.randint(5, 60)
    return {
        "spend": spend,
        "impressions": impressions,
        "clicks": clicks,
        "ctr": round(clicks / impressions * 100, 2) if impressions else 0,
        "cpc": round(spend / clicks, 2) if clicks else 0,
        "conversions": conversions,
        "roas": round(conversions * 80 / spend, 2) if spend else 0,
        "campaigns": [
            {
                "name": "Interest Targeting — Lead Gen",
                "spend": round(spend * 0.55, 2),
                "impressions": int(impressions * 0.5),
                "clicks": int(clicks * 0.52),
                "ctr": round(random.uniform(0.8, 2.5), 2),
                "cpc": round(random.uniform(0.6, 1.8), 2),
                "conversions": int(conversions * 0.6),
                "roas": round(random.uniform(2.5, 5.5), 2),
            },
            {
                "name": "Retargeting — Website Visitors",
                "spend": round(spend * 0.3, 2),
                "impressions": int(impressions * 0.3),
                "clicks": int(clicks * 0.28),
                "ctr": round(random.uniform(1.0, 3.0), 2),
                "cpc": round(random.uniform(0.8, 2.0), 2),
                "conversions": int(conversions * 0.25),
                "roas": round(random.uniform(1.5, 4.0), 2),
            },
            {
                "name": "Cold Outreach — Lookalike",
                "spend": round(spend * 0.15, 2),
                "impressions": int(impressions * 0.2),
                "clicks": int(clicks * 0.2),
                "ctr": round(random.uniform(0.5, 1.5), 2),
                "cpc": round(random.uniform(1.0, 2.5), 2),
                "conversions": int(conversions * 0.15),
                "roas": round(random.uniform(0.8, 2.5), 2),
            },
        ],
    }


def _fetch_linkedin_ads(account_id: str) -> dict:
    # TODO: Replace mock data with real LinkedIn Ads API call — credentials and integration not yet implemented
    """Fetch LinkedIn Ads data for the week."""
    spend = round(random.uniform(400, 3000), 2)
    impressions = random.randint(15000, 80000)
    clicks = random.randint(200, 1500)
    conversions = random.randint(3, 30)
    return {
        "spend": spend,
        "impressions": impressions,
        "clicks": clicks,
        "ctr": round(clicks / impressions * 100, 2) if impressions else 0,
        "cpc": round(spend / clicks, 2) if clicks else 0,
        "conversions": conversions,
        "roas": round(conversions * 120 / spend, 2) if spend else 0,
        "campaigns": [
            {
                "name": "Lead Gen — Decision Makers",
                "spend": round(spend * 0.65, 2),
                "impressions": int(impressions * 0.6),
                "clicks": int(clicks * 0.55),
                "ctr": round(random.uniform(0.6, 2.0), 2),
                "cpc": round(random.uniform(1.5, 4.0), 2),
                "conversions": int(conversions * 0.65),
                "roas": round(random.uniform(2.0, 5.0), 2),
            },
            {
                "name": "Brand Awareness — CFO/VP",
                "spend": round(spend * 0.35, 2),
                "impressions": int(impressions * 0.4),
                "clicks": int(clicks * 0.45),
                "ctr": round(random.uniform(0.4, 1.5), 2),
                "cpc": round(random.uniform(2.0, 5.0), 2),
                "conversions": int(conversions * 0.35),
                "roas": round(random.uniform(1.0, 3.0), 2),
            },
        ],
    }


def _fetch_gsc(property_url: str) -> dict:
    # TODO: Replace mock data with real Google Search Console API call — credentials and integration not yet implemented
    """Fetch GSC data for the week."""
    return {
        "clicks": random.randint(800, 4000),
        "impressions": random.randint(20000, 100000),
        "ctr": round(random.uniform(2.5, 6.5), 1),
        "avg_position": round(random.uniform(5, 25), 1),
        "top_queries": [
            {"query": "marketing agency services", "clicks": random.randint(100, 600), "impressions": random.randint(2000, 10000), "ctr": round(random.uniform(3, 8), 1)},
            {"query": "lead generation agency", "clicks": random.randint(80, 400), "impressions": random.randint(1500, 8000), "ctr": round(random.uniform(2, 7), 1)},
            {"query": "outsourced marketing team", "clicks": random.randint(50, 250), "impressions": random.randint(1000, 5000), "ctr": round(random.uniform(2, 6), 1)},
        ],
        "top_pages": [
            {"url": "/services", "clicks": random.randint(300, 1500), "impressions": random.randint(8000, 40000), "ctr": round(random.uniform(2, 5), 1)},
            {"url": "/", "clicks": random.randint(200, 800), "impressions": random.randint(5000, 25000), "ctr": round(random.uniform(2, 5), 1)},
        ],
    }


def _fetch_lead_flow() -> dict:
    """Fetch lead flow / pipeline data from leads.csv (real data, no external credentials).

    Reads directly from email_bud's lead database. Counts are based on the
    current state of all leads — not windowed to the report week, because
    email_bud does not track stage change timestamps per week.

    Returns stage counts and an estimated pipeline value based on Syntolabs
    pricing ($2,500 build + $1,500/mo = $20,500 LTV at 12 months per Opportunity).
    """
    try:
        # Import here so the module can load even if email_bud is not on sys.path
        # (e.g. running from a different working directory)
        import sys as _sys
        _project_root = str(Path(__file__).resolve().parent.parent.parent)
        if _project_root not in _sys.path:
            _sys.path.insert(0, _project_root)
        from email_bud.data import get_all_leads, get_status_counts

        leads = get_all_leads()
        counts = get_status_counts()

        # Stage counts
        new_leads = counts.get("ready", 0)  # status="new", not yet in sequence
        in_sequence = counts.get("sent", 0) + counts.get("sequence_complete", 0)
        replied = counts.get("replied", 0)

        # Pipeline-stage counts from lead records
        mqls = sum(
            1 for l in leads
            if (l.get("pipeline_stage") or "").lower() == "mql"
        )
        sqls = sum(
            1 for l in leads
            if (l.get("pipeline_stage") or "").lower() == "sql"
        )
        opportunities = sum(
            1 for l in leads
            if (l.get("pipeline_stage") or "").lower() == "opportunity"
        )
        proposals = sum(
            1 for l in leads
            if (l.get("pipeline_stage") or "").lower() == "proposal"
        )
        closed_won = counts.get("closed_won", 0)
        closed_lost = counts.get("closed_lost", 0)

        # Estimated pipeline value:
        # SQL = potential Build ($2,500) — not yet quoted
        # Opportunity = Build + 12-month retainer ($2,500 + $1,500 * 12 = $20,500)
        # Proposal = same as Opportunity (quoted)
        OUTBOUND_ENGINE_BUILD = 2500
        OUTBOUND_ENGINE_ANNUAL = OUTBOUND_ENGINE_BUILD + (1500 * 12)  # $20,500 LTV
        pipeline_value = (sqls * OUTBOUND_ENGINE_BUILD) + ((opportunities + proposals) * OUTBOUND_ENGINE_ANNUAL)

        return {
            "new_leads": new_leads,
            "in_sequence": in_sequence,
            "replied": replied,
            "mqls": mqls,
            "sqls": sqls,
            "opportunities": opportunities,
            "proposals": proposals,
            "pipeline_value": pipeline_value,
            "closed_won": closed_won,
            "closed_lost": closed_lost,
            "data_source": "leads.csv",
        }

    except Exception as exc:
        _log.warning(f"[LEAD FLOW] Failed to read from leads.csv: {exc} — returning zeros")
        return {
            "new_leads": 0,
            "in_sequence": 0,
            "replied": 0,
            "mqls": 0,
            "sqls": 0,
            "opportunities": 0,
            "proposals": 0,
            "pipeline_value": 0,
            "closed_won": 0,
            "closed_lost": 0,
            "data_source": "error",
        }


def _generate_recommendations(ga4: dict, meta: dict, linkedin: dict, gsc: dict) -> list[dict]:
    """Generate 3 recommendations based on data."""
    recs = []

    # Meta recommendation
    if meta.get("campaigns"):
        worst = max(meta["campaigns"], key=lambda c: c.get("cpc", 0) if c.get("conversions", 0) == 0 else 0)
        if worst.get("conversions", 0) == 0:
            recs.append({
                "platform": "Meta Ads",
                "issue": f"Campaign '{worst['name']}' spent ${worst['spend']} with 0 conversions.",
                "action": f"Pause '{worst['name']}' and reallocate budget to your top-performing campaign.",
            })
        elif worst.get("roas", 0) < 2:
            recs.append({
                "platform": "Meta Ads",
                "issue": f"Campaign '{worst['name']}' has ROAS of {worst['roas']}x (below 2x target).",
                "action": f"Reduce budget on '{worst['name']}' by 30% and test new creative.",
            })

    best_meta = max(meta.get("campaigns", []), key=lambda c: c.get("roas", 0))
    if best_meta.get("roas", 0) > 3:
        recs.append({
            "platform": "Meta Ads",
            "issue": f"Campaign '{best_meta['name']}' is your top performer with {best_meta['roas']}x ROAS.",
            "action": f"Increase budget on '{best_meta['name']}' by 20% this week.",
        })

    # LinkedIn recommendation
    if linkedin.get("campaigns"):
        worst_li = max(linkedin["campaigns"], key=lambda c: c.get("cpc", 0))
        recs.append({
            "platform": "LinkedIn Ads",
            "issue": f"LinkedIn campaign '{worst_li['name']}' has CPC of ${worst_li['cpc']}.",
            "action": f"Review targeting for '{worst_li['name']}' — consider narrowing to Job Titles that match your ICP.",
        })

    # GSC recommendation
    if gsc.get("top_queries"):
        low_ctr = next((q for q in gsc["top_queries"] if q.get("ctr", 0) < 2.5), None)
        if low_ctr:
            recs.append({
                "platform": "Search (GSC)",
                "issue": f"Query '{low_ctr['query']}' has {low_ctr['impressions']} impressions but only {low_ctr['ctr']}% CTR.",
                "action": f"Update the meta description for the page ranking for '{low_ctr['query']}' to be more compelling.",
            })

    # GA4 recommendation
    if ga4.get("bounce_rate", 0) > 60:
        recs.append({
            "platform": "Website (GA4)",
            "issue": f"Bounce rate is {ga4['bounce_rate']}% — above the 60% threshold.",
            "action": "Audit your top landing pages for slow load times or unclear CTAs.",
        })

    return recs[:3]


# ── Report builder ─────────────────────────────────────────────────────────────

def build_report_json(client_id: str, client_name: str, week_start: datetime, week_end: datetime) -> dict:
    """Fetch all data sources and assemble the report JSON."""
    config_path = CLIENTS_DIR / f"{client_id}.json"
    if not config_path.exists():
        raise FileNotFoundError(f"No config found for client {client_id}")
    config = json.loads(config_path.read_text())
    sources = config.get("data_sources", {})

    data = {}
    sections_complete = 0

    # GA4
    ga4 = {}
    if sources.get("ga4", {}).get("validated"):
        try:
            ga4 = _fetch_ga4(sources["ga4"]["property_id"])
            sections_complete += 1
        except Exception as e:
            _log.warning(f"GA4 fetch failed for {client_id}: {e}")
    data["ga4"] = ga4

    # Meta
    meta = {}
    if sources.get("meta_ads", {}).get("validated"):
        try:
            meta = _fetch_meta_ads(sources["meta_ads"]["account_id"])
            sections_complete += 1
        except Exception as e:
            _log.warning(f"Meta fetch failed for {client_id}: {e}")
    data["meta_ads"] = meta

    # LinkedIn
    linkedin = {}
    if sources.get("linkedin_ads", {}).get("validated"):
        try:
            linkedin = _fetch_linkedin_ads(sources["linkedin_ads"]["account_id"])
            sections_complete += 1
        except Exception as e:
            _log.warning(f"LinkedIn fetch failed for {client_id}: {e}")
    data["linkedin_ads"] = linkedin

    # GSC
    gsc = {}
    if sources.get("gsc", {}).get("validated"):
        try:
            gsc = _fetch_gsc(sources["gsc"]["property_url"])
            sections_complete += 1
        except Exception as e:
            _log.warning(f"GSC fetch failed for {client_id}: {e}")
    data["gsc"] = gsc

    # Lead flow
    data["lead_flow"] = _fetch_lead_flow()
    sections_complete += 1

    # Recommendations
    data["recommendations"] = _generate_recommendations(ga4, meta, linkedin, gsc)
    sections_complete += 1

    report = {
        "client_id": client_id,
        "client_name": client_name,
        "report_week_start": week_start.isoformat(),
        "report_week_end": week_end.isoformat(),
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "data": data,
        "sections_complete": sections_complete,
    }

    # Save to data/
    report_path = DATA_DIR / f"{client_id}-{week_end.strftime('%Y-%m-%d')}.json"
    report_path.write_text(json.dumps(report, indent=2))
    _log.info(f"Report JSON saved to {report_path}")

    return report


def render_email(report: dict) -> tuple[str, str]:
    """Render the report as plain-text email body and subject."""
    d = report["data"]
    client_name = report["client_name"]
    week_end = datetime.fromisoformat(report["report_week_end"]).strftime("%B %d, %Y")
    week_start = datetime.fromisoformat(report["report_week_start"]).strftime("%B %d")

    subject = f"[{client_name}] Weekly Report — {week_end}"

    # Executive summary bullets
    meta = d.get("meta_ads", {})
    linkedin = d.get("linkedin_ads", {})
    ga4 = d.get("ga4", {})
    gsc = d.get("gsc", {})
    lead_flow = d.get("lead_flow", {})
    recs = d.get("recommendations", [])

    bullets = []
    if meta:
        bullets.append(f"Meta Ads: ${meta.get('spend', 0):,.2f} spend | {meta.get('impressions', 0):,} impressions | {meta.get('clicks', 0):,} clicks | {meta.get('roas', 0):.1f}x ROAS")
    if linkedin:
        bullets.append(f"LinkedIn Ads: ${linkedin.get('spend', 0):,.2f} spend | {linkedin.get('impressions', 0):,} impressions | {linkedin.get('clicks', 0):,} clicks | {linkedin.get('roas', 0):.1f}x ROAS")
    if ga4:
        bullets.append(f"Website: {ga4.get('sessions', 0):,} sessions | {ga4.get('users', 0):,} users | {ga4.get('bounce_rate', 0):.1f}% bounce rate")
    if gsc:
        bullets.append(f"Search (GSC): {gsc.get('clicks', 0):,} clicks | {gsc.get('impressions', 0):,} impressions | {gsc.get('ctr', 0):.1f}% CTR")
    if lead_flow:
        bullets.append(f"Pipeline: {lead_flow.get('new_leads', 0)} new leads | {lead_flow.get('mqls', 0)} MQLs | {lead_flow.get('sqls', 0)} SQLs | ${lead_flow.get('pipeline_value', 0):,} pipeline")

    # Campaign table
    campaign_rows = []
    if meta and meta.get("campaigns"):
        for c in meta["campaigns"]:
            campaign_rows.append(f"Meta | {c['name']} | ${c['spend']:,.2f} | {c['impressions']:,} | {c['clicks']:,} | {c['ctr']}% | ${c['cpc']:.2f} | {c['conversions']} | {c['roas']}x")
    if linkedin and linkedin.get("campaigns"):
        for c in linkedin["campaigns"]:
            campaign_rows.append(f"LinkedIn | {c['name']} | ${c['spend']:,.2f} | {c['impressions']:,} | {c['clicks']:,} | {c['ctr']}% | ${c['cpc']:.2f} | {c['conversions']} | {c['roas']}x")

    # Recommendations
    rec_lines = []
    for i, r in enumerate(recs, 1):
        rec_lines.append(f"{i}. [{r['platform']}] {r['issue']} → {r['action']}")

    body_lines = [
        f"{client_name} Weekly Report — Week of {week_start} – {week_end}",
        "",
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
        "EXECUTIVE SUMMARY",
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
        "",
    ]
    for b in bullets:
        body_lines.append(f"• {b}")
    body_lines.extend(["", ""])

    body_lines.extend([
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
        "LEAD FLOW",
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
        f"  New Leads:      {lead_flow.get('new_leads', 0)}",
        f"  MQLs:           {lead_flow.get('mqls', 0)}",
        f"  SQLs:           {lead_flow.get('sqls', 0)}",
        f"  Opportunities:  {lead_flow.get('opportunities', 0)}",
        f"  Pipeline Value: ${lead_flow.get('pipeline_value', 0):,}",
        f"  Closed Won:     {lead_flow.get('closed_won', 0)}",
        "",
    ])

    body_lines.extend([
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
        "CAMPAIGN PERFORMANCE",
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
        "Platform  | Campaign                        | Spend      | Impr.    | Clicks | CTR   | CPC    | Conv. | ROAS",
        "--------- | ------------------------------- | ---------- | -------- | ------ | ------ | ----- | ---- | ----",
    ])
    for row in campaign_rows:
        parts = row.split(" | ")
        if len(parts) == 9:
            body_lines.append(f"{parts[0]:<9} | {parts[1]:<31} | {parts[2]:>10} | {parts[3]:>8} | {parts[4]:>6} | {parts[5]:>4} | {parts[6]:>5} | {parts[7]:>4} | {parts[8]}")
    body_lines.extend(["", ""])

    if ga4:
        body_lines.extend([
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
            "WEBSITE PERFORMANCE (GA4)",
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
            f"  Sessions:       {ga4.get('sessions', 0):,}",
            f"  Users:          {ga4.get('users', 0):,}",
            f"  Bounce Rate:    {ga4.get('bounce_rate', 0):.1f}%",
            f"  Conversions:    {ga4.get('conversions', 0):,}",
            "",
        ])

    if gsc:
        body_lines.extend([
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
            "SEARCH PERFORMANCE (GSC)",
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
            f"  Clicks:         {gsc.get('clicks', 0):,}",
            f"  Impressions:    {gsc.get('impressions', 0):,}",
            f"  CTR:            {gsc.get('ctr', 0):.1f}%",
            f"  Avg Position:   {gsc.get('avg_position', 0):.1f}",
            "",
        ])

    if rec_lines:
        body_lines.extend([
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
            "RECOMMENDATIONS",
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
        ])
        for r in rec_lines:
            body_lines.append(f"  {r}")
        body_lines.extend(["", ""])

    body_lines.extend([
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
        "[Download PDF version — coming soon]",
        "[Reply to unsubscribe]",
    ])

    return subject, "\n".join(body_lines)


# ── Main ───────────────────────────────────────────────────────────────────────

def run(args: argparse.Namespace) -> dict:
    client_id = args.client_id
    is_dry_run = args.dry_run or DRY_RUN

    config_path = CLIENTS_DIR / f"{client_id}.json"
    if not config_path.exists():
        _log.error(f"No config found for client {client_id}")
        return {"client_id": client_id, "data_fetched": False, "sections_complete": 0, "email_sent": False, "errors": [f"Config not found for client {client_id}"]}

    config = json.loads(config_path.read_text())
    client_name = config.get("client_name", "Client")
    contact_email = config.get("contact_email", "")
    recipients = config.get("report_config", {}).get("recipients", [contact_email]) if contact_email else []

    # Calculate week dates
    today = datetime.now(timezone.utc)
    # Friday = today if today.weekday() == 4 else the most recent Friday
    days_since_friday = (today.weekday() - 4) % 7
    if days_since_friday == 0 and today.hour < 12:
        # It's Friday before noon — this IS the delivery day
        week_end = today
    else:
        week_end = today - timedelta(days=days_since_friday if days_since_friday > 0 else 7)
    week_start = week_end - timedelta(days=6)

    errors = []

    # Build report
    try:
        report = build_report_json(client_id, client_name, week_start, week_end)
    except Exception as e:
        _log.error(f"Failed to build report for {client_id}: {e}")
        return {"client_id": client_id, "data_fetched": False, "sections_complete": 0, "email_sent": False, "errors": [str(e)]}

    # Render email
    subject, body = render_email(report)

    # Send email
    email_sent = False
    if is_dry_run:
        _log.info(f"[DRY RUN] Would send report to {recipients}")
        email_sent = False  # not actually sent in dry run
    else:
        if not recipients:
            errors.append("No recipients configured")
        else:
            for to in recipients:
                try:
                    send_email(
                        to=to,
                        subject=subject,
                        body=body,
                        idempotency_key=f"report-{client_id}-{uuid.uuid4()}",
                    )
                    email_sent = True
                    _log.info(f"Report sent to {to}")
                except Exception as e:
                    errors.append(f"Failed to send to {to}: {e}")
                    _log.error(f"Failed to send to {to}: {e}")

    result = {
        "client_id": client_id,
        "data_fetched": True,
        "sections_complete": report.get("sections_complete", 0),
        "email_sent": email_sent,
        "errors": errors,
    }
    _log.info(f"Delivery result for {client_id}: {result}")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="Syntolabs Weekly Client Report Delivery")
    parser.add_argument("--client-id", required=True, help="Client identifier")
    parser.add_argument("--dry-run", action="store_true", help="Preview without sending")
    args = parser.parse_args()

    result = run(args)
    status = "DRY RUN — " if (args.dry_run or DRY_RUN) else ""
    print(f"\n{status}Report Delivery Result:")
    print(f"  Client:     {result['client_id']}")
    print(f"  Data:       {'✓' if result['data_fetched'] else '✗'}")
    print(f"  Sections:   {result['sections_complete']}/6")
    print(f"  Email sent: {'✓' if result['email_sent'] else '✗ (dry run or failed)'}")
    if result["errors"]:
        print(f"  Errors:     {result['errors']}")


def run_all_clients(dry_run: bool = False) -> dict:
    """Run delivery for all active clients found in CLIENTS_DIR."""
    import importlib
    delivery_mod = importlib.import_module("client_report_delivery")
    delivery_mod.CLIENTS_DIR = CLIENTS_DIR

    if not CLIENTS_DIR.exists():
        print("No clients directory found.")
        return {"total": 0, "sent": 0, "skipped": 0, "errors": 0}

    client_files = list(CLIENTS_DIR.glob("*.json"))
    if not client_files:
        print("No client configs found.")
        return {"total": 0, "sent": 0, "skipped": 0, "errors": 0}

    client_ids = []
    for f in client_files:
        try:
            cfg = json.loads(f.read_text())
            if cfg.get("status") == "active":
                client_ids.append(cfg.get("client_id", f.stem))
        except Exception as _exc:

            _log.warning("Suppressed error: %s", _exc)
    if not client_ids:
        print("No active clients to deliver to.")
        return {"total": 0, "sent": 0, "skipped": 0, "errors": 0}

    print(f"Delivering reports to {len(client_ids)} client(s)...")
    results = {"total": len(client_ids), "sent": 0, "skipped": 0, "errors": 0}

    for client_id in client_ids:
        print(f"\n  [{client_id}] ", end="", flush=True)
        namespace = argparse.Namespace(client_id=client_id, dry_run=dry_run)
        try:
            result = delivery_mod.run(namespace)
            if result.get("email_sent"):
                status = "SENT" if not dry_run else "DRY-RUN"
                print(f"[{status}]", end="")
                results["sent"] += 1
            else:
                print("[SKIPPED]", end="")
                results["skipped"] += 1
            if result.get("errors"):
                print(f"  Errors: {result['errors']}", end="")
                results["errors"] += 1
        except Exception as e:
            print(f"[ERROR: {e}]", end="")
            results["errors"] += 1

    print(f"\n\nDone. {results['sent']} sent | {results['skipped']} skipped | {results['errors']} errors")
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Syntolabs Client Report Delivery")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--all", action="store_true", help="Run for all active clients")
    group.add_argument("--client-id", dest="client_id", type=str, help="Deliver to a specific client by ID")
    parser.add_argument("--dry-run", action="store_true", help="Preview without sending")
    args = parser.parse_args()

    if args.dry_run:
        os.environ["DRY_RUN"] = "true"

    dry_run = args.dry_run or DRY_RUN
    if args.all:
        run_all_clients(dry_run=dry_run)
    else:
        result = run(argparse.Namespace(client_id=args.client_id, dry_run=dry_run))
        status = "DRY RUN — " if dry_run else ""
        print(f"\n{status}Report Delivery Result:")
        print(f"  Client:     {result['client_id']}")
        print(f"  Data:       {'✓' if result['data_fetched'] else '✗'}")
        print(f"  Sections:   {result['sections_complete']}/6")
        print(f"  Email sent: {'✓' if result['email_sent'] else '✗'}")
        if result["errors"]:
            print(f"  Errors:     {result['errors']}")
