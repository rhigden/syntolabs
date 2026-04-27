#!/usr/bin/env python3
"""
proposal_machine.py — Unified proposal pipeline CLI.

When run as a script (not imported), add project root to sys.path so
email_bud can be imported as a package.
"""
from __future__ import annotations

import sys
from pathlib import Path

# Allow 'email_bud' package imports when running as a script
if __name__ == "__main__":
    _root = Path(__file__).resolve().parent.parent.parent  # cli → email_bud → project root
    if str(_root) not in sys.path:
        sys.path.insert(0, str(_root))

import argparse
import json
import logging
import os
import re
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from email_bud.shared.base import is_dry_run
from email_bud.data import get_lead_by_id, get_all_leads, update_lead
from email_bud.crm_tasks import create_task

_log = logging.getLogger(__name__)

REPO_ROOT = Path(__file__).parent.parent.parent
DRAFTS_DIR = REPO_ROOT / "ops" / "proposals" / "drafts"
SENT_DIR = REPO_ROOT / "ops" / "proposals" / "sent"
CASE_STUDIES_DIR = REPO_ROOT / "ops" / "proposals" / "case-studies"
TEMPLATE_PATH = REPO_ROOT / "ops" / "proposals" / "templates" / "standard-proposal.md"
VOICE_PATH = REPO_ROOT / "ops" / "proposals" / "config" / "proposal-voice.md"

DRAFTS_DIR.mkdir(parents=True, exist_ok=True)
SENT_DIR.mkdir(parents=True, exist_ok=True)

# ── Module pricing ─────────────────────────────────────────────────────────────

MODULE_PRICING: dict[str, dict] = {
    "Outbound Engine": {"build": 2500, "monthly": 1500},
    "Proposal Machine": {"build": 2000, "monthly": 1000},
    "UGC + Social Proof": {"build": 1500, "monthly": 800},
    "Client Reporting": {"build": 1500, "monthly": 800},
    "Content Distribution": {"build": 1500, "monthly": 800},
    "Full Stack": {"build": 8500, "monthly": 3500},
}

ICPT = {
    "fit_score_proceed": 70,
    "fit_score_qualify": 50,
    "engagement_score_proceed": 150,
}

# ══════════════════════════════════════════════════════════════════════════════
# STEP 1: ASSESS
# ══════════════════════════════════════════════════════════════════════════════

def assess_lead(lead_id: str, verbose: bool = False) -> dict:
    """Assess whether a lead is ICP-ready for a proposal."""
    lead = get_lead_by_id(lead_id)
    if not lead:
        return {"status": "error", "message": f"Lead {lead_id} not found"}

    fit_score = int(lead.get("fit_score") or 0)
    engagement_score = int(lead.get("engagement_score") or 0)
    total_score = int(lead.get("total_score") or 0)

    company_size = _extract_company_size(lead)
    industry_fit = _extract_industry_fit(lead)
    urgency = _extract_urgency_signals(lead)
    deal_size = _estimate_deal_size(lead, industry_fit, company_size)

    icp_component = fit_score
    engagement_component = min(engagement_score, 200)
    if industry_fit == "strong":
        combined = icp_component * 0.5 + (engagement_component * 0.5)
    elif industry_fit == "neutral":
        combined = icp_component * 0.7 + (engagement_component * 0.3)
    else:
        combined = icp_component * 0.8 - 20
    combined = max(0, min(100, round(combined, 1)))

    risk_factors: list[str] = []
    if combined >= ICPT["fit_score_proceed"] or engagement_score >= ICPT["engagement_score_proceed"]:
        recommendation = "proceed"
    elif combined >= ICPT["fit_score_qualify"]:
        recommendation = "qualify_first"
        risk_factors = [f"Fit score {fit_score}/100 — partial ICP match", f"Industry fit: {industry_fit}"]
    else:
        recommendation = "skip"
        risk_factors = [f"Fit score {fit_score}/100 — below ICP threshold", f"Industry fit: {industry_fit}"]

    if urgency["is_urgent"] and recommendation == "skip":
        recommendation = "qualify_first"
        risk_factors.append("Urgency signals present")

    report = {
        "lead_id": lead_id,
        "company": lead.get("company", "Unknown"),
        "contact_name": lead.get("name", "Unknown"),
        "pipeline_stage": lead.get("pipeline_stage"),
        "scores": {"fit_score": fit_score, "engagement_score": engagement_score,
                   "total_score": total_score, "combined_icp_score": combined},
        "icp_signals": {"company_size": company_size, "industry_fit": industry_fit},
        "urgency": urgency,
        "deal_estimate": deal_size,
        "recommendation": recommendation,
        "risk_factors": [r for r in risk_factors if r],
    }
    if verbose:
        report["_lead_snapshot"] = {
            "status": lead.get("status"), "pipeline_stage": lead.get("pipeline_stage"),
            "enriched_is_agency": lead.get("enriched_is_agency"),
            "enriched_team_size": lead.get("enriched_team_size"),
            "enriched_description": (lead.get("enriched_description") or "")[:200],
        }

    _log.info(f"[ASSESS] lead={lead_id} company={report['company']} "
              f"fit={fit_score} engagement={engagement_score} combined={combined} rec={recommendation}")
    return report


def _extract_company_size(lead: dict) -> int | None:
    team_size = lead.get("enriched_team_size", "")
    if not team_size:
        return None
    m = re.search(r"\d+", str(team_size))
    return int(m.group()) if m else None


def _extract_industry_fit(lead: dict) -> str:
    desc = (lead.get("enriched_description") or "").lower()
    services = (lead.get("enriched_services") or "").lower()
    combined = desc + " " + services
    positive = ["marketing", "agency", "lead gen", "lead generation", "seo", "ppc",
                "content", "social media", "advertising", "growth", "funnel", "crm"]
    negative = ["saas", "software", "fintech", "healthcare", "edtech", "ecommerce",
                "e-commerce", "marketplace", "developer", "infrastructure"]
    pos_matches = [k for k in positive if k in combined]
    neg_matches = [k for k in negative if k in combined]
    if neg_matches and not pos_matches:
        return "weak"
    if pos_matches:
        return "strong"
    return "neutral"


def _extract_urgency_signals(lead: dict) -> dict:
    urgency_factors = []
    audit_booked = lead.get("audit_booked_at")
    if audit_booked:
        try:
            audit_dt = datetime.fromisoformat(audit_booked.replace("Z", "+00:00"))
            days = (datetime.now(timezone.utc) - audit_dt).days
            if days <= 3:
                urgency_factors.append(f"Audit booked {days} days ago — high intent")
            elif days <= 14:
                urgency_factors.append(f"Audit booked {days} days ago")
        except (ValueError, TypeError):
            pass
    last_reply = lead.get("last_reply_at")
    if last_reply:
        try:
            reply_dt = datetime.fromisoformat(last_reply.replace("Z", "+00:00"))
            hours = (datetime.now(timezone.utc) - reply_dt).total_seconds() / 3600
            if hours < 48:
                urgency_factors.append("Replied within last 48 hours")
        except (ValueError, TypeError):
            pass
    stage = lead.get("pipeline_stage", "")
    if stage == "SQL":
        urgency_factors.append("Passed SQL stage — warm")
    elif stage == "Proposal":
        urgency_factors.append("Already received proposal — following up")
    return {"factors": urgency_factors, "is_urgent": len(urgency_factors) >= 2}


def _estimate_deal_size(lead: dict, industry_fit: str, company_size: int | None) -> dict:
    base_build = base_monthly = 0
    confidence = "low"
    if industry_fit == "strong":
        base_build, base_monthly, confidence = 2500, 1500, "medium"
    elif industry_fit == "neutral":
        base_build, base_monthly, confidence = 1500, 800, "low"
    if company_size:
        if 5 <= company_size <= 10:
            base_build, base_monthly, confidence = max(base_build, 2500), max(base_monthly, 1500), "medium"
        elif company_size > 10:
            base_build, base_monthly, confidence = max(base_build, 4000), max(base_monthly, 2000), "high"
        elif company_size < 3:
            base_build, base_monthly = min(base_build, 1500), min(base_monthly, 800)
    return {"estimated_build": base_build, "estimated_monthly": base_monthly,
            "confidence": confidence, "note": "Estimate based on ICP signals"}


# ══════════════════════════════════════════════════════════════════════════════
# STEP 2: EXTRACT
# ══════════════════════════════════════════════════════════════════════════════

PAIN_MODULE_MAP = [
    (re.compile(r"(leads?[^\w]+(go|cold|dark|quiet|latent)|pipeline[^\w]+(empty|dry|thin)|"
                r"no[^\w]+follow[\s-]?up|need[^\w]+outbound|prospecting[^\w]+slow|"
                r"no[^\w]+prospect)", re.IGNORECASE), "Outbound Engine"),
    (re.compile(r"(proposal[^\w]+(take|long|slow|3[\s-]?hour)|write[^\w]+from[^\w]+scratch|"
                r"proposal[^\w]+process|proposal[^\w]+messy|custom[^\w]+proposal[^\w]+slow)",
                re.IGNORECASE), "Proposal Machine"),
    (re.compile(r"(no[^\w]+case[^\w]+stud|no[^\w]+testimonial|no[^\w]+social[^\w]+proof|"
                r"nothing[^\w]+to[^\w]+show|ugc[^\w]+(none|missing|empty)|proof[^\w]+library)",
                re.IGNORECASE), "UGC + Social Proof"),
    (re.compile(r"(report[^\w]+(Friday|manual|compile|hour)|client[^\w]+report[^\w]+(manual|hour|weekly)|"
                r"friday[^\w]+gone|pull[^\w]+data|reporting[^\w]+(hour|manual|week))",
                re.IGNORECASE), "Client Reporting"),
    (re.compile(r"(no[^\w]+content|not[^\w]+(post|posting|consistent)|"
                r"need[^\w]+to[^\w]+(be[^\w]+everywhere|everywhere)|"
                r"content[^\w]+(missing|none|inconsistent)|distribution[^\w]+(none|manual))",
                re.IGNORECASE), "Content Distribution"),
]


def extract(text: str, lead_id: str | None = None) -> dict:
    """Extract structured insights from raw call text."""
    crm_data: dict = {}
    if lead_id:
        lead = get_lead_by_id(lead_id)
        if lead:
            crm_data = {"crm_company": lead.get("company", ""), "crm_name": lead.get("name", ""),
                        "crm_email": lead.get("email", ""),
                        "crm_fit_score": lead.get("fit_score", ""),
                        "crm_engagement_score": lead.get("engagement_score", "")}

    pain_points = _extract_pain_points(text)
    current_solution = _extract_current_solution(text)
    timeline = _extract_timeline(text)
    budget = _extract_budget(text)
    competitors = _extract_competitors(text)
    icp = _assess_icp(text)
    modules = _map_modules(pain_points)
    name, company = _extract_name_and_company(text)
    name = crm_data.get("crm_name") or name
    company = crm_data.get("crm_company") or company

    result = {
        "extracted_at": datetime.now(timezone.utc).isoformat(), "lead_id": lead_id,
        "crm_data": crm_data, "company": company, "contact_name": name,
        "contact_role": None, "pain_points": pain_points,
        "current_solution": current_solution, "tried_before": None,
        "timeline_urgency": timeline, "budget_signals": budget,
        "decision_maker": _extract_decision_maker(text),
        "stakeholders_mentioned": None, "competitors_mentioned": competitors,
        "icp_fit": icp, "recommended_modules": modules,
        "raw_text_length": len(text), "status": "success",
    }
    _log.info(f"[EXTRACT] lead_id={lead_id} company={company} pains={len(pain_points)} "
              f"modules={[m['module'] for m in modules]} icp_score={icp['score']}")
    return result


def _extract_pain_points(text: str) -> list[str]:
    sentences = re.split(r"[.!?\n]", text)
    pains: list[tuple[int, str]] = []
    seen: set[str] = set()
    for i, s in enumerate(sentences):
        s = s.strip()
        if not s or len(s) < 15 or len(s) > 400:
            continue
        for pattern, _ in PAIN_MODULE_MAP:
            if pattern.search(s):
                key = s.lower()[:60]
                if key not in seen:
                    seen.add(key)
                    pains.append((i, s))
                break
    return [p[1] for p in sorted(pains)[:5]]


def _extract_current_solution(text: str) -> str | None:
    patterns = [
        r"(?:currently|right\s+now|at\s+the\s+moment)\s+(?:we[^\w]+|I[^\w]+|they[^\w]+)?(.+?)(?:[.,]|$)",
        r"(?:using|running|on|with)\s+(?:the\s+)?([A-Za-z0-9\s]+?)(?:\s+for|\s+and|\s+to|\.|,|$)",
        r"(?:we've?\s+been|have\s+been)\s+(?:using|running|on)\s+(.+?)(?:[.,]|$)",
    ]
    for pat in patterns:
        m = re.search(pat, text, re.IGNORECASE)
        if m:
            val = m.group(1).strip()
            if len(val) > 3:
                return val[:200]
    return None


def _extract_timeline(text: str) -> str | None:
    patterns = [
        (r"asap|urgent|hurry|emergency|right\s+away", "ASAP"),
        (r"next\s+week|by\s+next\s+week|this\s+week", "This week"),
        (r"next\s+month|by\s+next\s+month|within\s+(?:a\s+)?month", "Within a month"),
        (r"quarter|3\s*months?|90\s*days", "This quarter"),
        (r"just\s+looking|no\s+timeline|thinking|considering|whenever", "No urgency stated"),
    ]
    for pat, label in patterns:
        if re.search(pat, text.lower()):
            return label
    return None


def _extract_budget(text: str) -> str | None:
    patterns = [r"\$\d[\d,]*(?:\.\d{2})?(?:k|K)|\$\d[\d,]*\s*(?:dollar|usd|eur|pound)s?",
                r"(?:budget|budgeted)\s+(?:of\s+)?(?:around\s+)?\$?\d[\d,]*(?:k|K)?",
                r"(?:can\s+t?afford|cannot\s+t?afford|can't\s+t?afford)\s+\$?\d[\d,]*(?:k|K)?"]
    for pat in patterns:
        m = re.search(pat, text, re.IGNORECASE)
        if m:
            return m.group(0).strip()[:100]
    return None


def _extract_decision_maker(text: str) -> str | None:
    if re.search(r"just\s+me|I[' ]?m\s+the\s+only|sole|only\s+decision|founder.*only", text, re.IGNORECASE):
        return "Solo decision — founder"
    if re.search(r"need\s+to\s+(check|run|loop|ask|talk)\s+", text, re.IGNORECASE):
        return "Needs to consult — others involved"
    if re.search(r"(co-?founder|partner|co-?owner)", text, re.IGNORECASE):
        return "Partnership"
    return None


def _extract_competitors(text: str) -> list[str]:
    known = ["clay|gentle", "phantombuster", "instantly", "mailshake", "outreach",
             "hubspot", "salesforce", "pipedrive", "zapier", "make.com",
             "linkedin", "coldiq"]
    found = []
    for kw in known:
        if re.search(rf"\b{kw}\b", text, re.IGNORECASE):
            found.append(kw.replace("|", " / ").title())
    return list(dict.fromkeys(found))


def _assess_icp(text: str) -> dict:
    score = 0
    reasons: list[str] = []
    if re.search(r"(founder|ceo|founder[\s]+led|agency|marketing|lead\s+gen)", text, re.IGNORECASE):
        score += 30; reasons.append("Founder-led or agency")
    if re.search(r"\b\d[\d]\s*(?:-|\s+)\s*\d[\d]\s*(?:employee|people|person|staff)", text, re.IGNORECASE):
        score += 25; reasons.append("Company size matches ICP (2-10)")
    if re.search(r"\$\d+[Kk](?:\s*(?:-|to)\s*)?\$?\d+[Kk]|\d+M\s+ARR", text, re.IGNORECASE):
        score += 20; reasons.append("Revenue mentioned")
    if re.search(r"(booked|audit|discovery|call|calendly)", text, re.IGNORECASE):
        score += 15; reasons.append("Audit/discovery call done")
    if re.search(r"(outbound|proposal|report|ugc|content|follow[\s-]?up)", text, re.IGNORECASE):
        score += 10; reasons.append("Relevant pain point")
    if re.search(r"enterprise|fortune|1000\+|large\s+corp", text, re.IGNORECASE):
        score -= 40; reasons.append("Enterprise — ICP mismatch")
    if re.search(r"solo|freelancer|one[\s-]?person|contractor", text, re.IGNORECASE):
        score -= 20; reasons.append("Solo freelancer")
    score = max(0, min(100, score))
    verdict = "Strong ICP fit — proceed" if score >= 70 else \
              "Partial ICP fit — include risk factors" if score >= 50 else "Weak ICP fit"
    return {"score": score, "reasons": reasons, "verdict": verdict}


def _map_modules(pain_points: list[str]) -> list[dict]:
    modules: list[dict] = []
    seen: set[str] = set()
    for pain in pain_points:
        for pattern, module in PAIN_MODULE_MAP:
            if pattern.search(pain) and module not in seen:
                seen.add(module)
                modules.append({"module": module, "matched_on": pain[:100]})
    return modules


def _extract_name_and_company(text: str) -> tuple[str | None, str | None]:
    name_match = re.search(
        r"(?:founder|ceo|founder[\s]+and|owner|director|head[^\w]+)\s+(?:of\s+)?([A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z]+)*)",
        text)
    company_match = re.search(
        r"(?:at|from|at\s+)([A-Z][a-zA-Z0-9]+(?:\s+[A-Z][a-zA-Z0-9]+)*)\s*(?:\.|,|$|\n)", text)
    return (name_match.group(1) if name_match else None,
            company_match.group(1) if company_match else None)


# ══════════════════════════════════════════════════════════════════════════════
# STEP 3: BUILD
# ══════════════════════════════════════════════════════════════════════════════

MODULE_DESCRIPTIONS: dict[str, dict] = {
    "Outbound Engine": {
        "solves": "The leads coming in aren't the problem — it's the ones going dark. Your pipeline is half-full of people who went quiet after the first email. We fix the follow-up system so every lead gets a response.",
        "bullets": ["AI-powered lead research and enrichment for every prospect",
                    "5-step personalized cold email sequence that fires on schedule",
                    "Automated reply detection — stops the sequence the moment they respond",
                    "Weekly pipeline report so you see exactly what's in flight"]},
    "Proposal Machine": {
        "solves": "Every proposal starts from a blank page. You spend hours finding the right case study, formatting it, rewriting the intro. We fix that.",
        "bullets": ["Discovery call notes → formatted proposal in under 10 minutes",
                    "Your past proposals as a style library so every new one sounds like you",
                    "Real-time pain point extraction from what the client said",
                    "Case studies pulled and matched automatically"]},
    "UGC + Social Proof": {
        "solves": "You're winning work but you can't prove it. No case studies, no testimonials, nothing to show the next prospect. We build the system that collects and formats your wins automatically.",
        "bullets": ["Automated testimonial requests at project milestones",
                    "Results reformatted for LinkedIn, email, and proposals",
                    "Ongoing proof library that grows with every client win"]},
    "Client Reporting": {
        "solves": "Your Friday is gone. Every week you spend 2-4 hours pulling data and formatting a report for clients. We automate the whole thing.",
        "bullets": ["Connections to GA4, Meta Ads, LinkedIn Ads",
                    "Weekly branded PDF report delivered to your clients automatically",
                    "Custom metrics per client — no manual work"]},
    "Content Distribution": {
        "solves": "You know you should be posting but there's always something more urgent. We build the system that turns one piece of long-form content into a week's worth of platform-native posts.",
        "bullets": ["1 long-form piece → 10 short-form outputs (clips, carousels, threads, emails)",
                    "Platform-native formatting for LinkedIn, Twitter, Instagram",
                    "Content calendar and scheduling — automated"]},
}


def _load_case_study(filename: str) -> dict | None:
    path = CASE_STUDIES_DIR / filename
    if not path.exists():
        return None
    text = path.read_text()
    result: dict[str, Any] = {"filename": filename, "raw": text}
    title_m = re.search(r"^## (.+)$", text, re.MULTILINE)
    if title_m:
        result["title"] = title_m.group(1).strip()
    for field in ["Problem", "Solution", "Result"]:
        m = re.search(rf"\*\*{field}:\*\*\s*(.+?)(?:\n|$)", text, re.DOTALL)
        if m:
            result[field.lower()] = m.group(1).strip()
    outcomes = re.findall(r"^\s*-\s*\*\*(.+?)\*\*\s*[-–]\s*(.+?)$", text, re.MULTILINE)
    if outcomes:
        result["outcomes"] = [{"metric": m, "description": d} for m, d in outcomes]
    return result


def _match_case_studies(modules: list[dict]) -> list[dict]:
    all_cs = []
    for f in CASE_STUDIES_DIR.glob("*.md"):
        if f.name == "template.md":
            continue
        cs = _load_case_study(f.name)
        if cs:
            all_cs.append(cs)
    if not all_cs:
        return []
    module_names = [m["module"] for m in modules]
    scored = []
    for cs in all_cs:
        score = 0
        title_lower = cs.get("title", "").lower()
        for mod in module_names:
            mod_lower = mod.lower()
            if mod_lower in title_lower:
                score += 3
            if mod_lower.replace(" ", "") in title_lower.replace(" ", ""):
                score += 2
        scored.append((score, cs))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [cs for _, cs in scored[:2]]


def _format_price(n: int) -> str:
    return f"${n:,}"


def _build_situation(insights: dict) -> str:
    pains = insights.get("pain_points", [])
    current = insights.get("current_solution")
    lines = []
    if pains:
        lines.append(f"You told me: \"{pains[0]}\"")
        if len(pains) > 1:
            lines.append(f"And: \"{pains[1]}\"")
        if len(pains) > 2:
            lines.append(f"And: \"{pains[2]}\"")
    if current:
        lines.append(f"\nRight now you're running {current}.")
    return "\n".join(lines) if lines else "[Extract more detail from the call notes]"


def _build_problem(insights: dict) -> str:
    pains = insights.get("pain_points", [])
    timeline = insights.get("timeline_urgency", "No urgency stated")
    budget = insights.get("budget_signals")
    lines = []
    if pains:
        lines.append(f"If {insights.get('company', 'your agency')} doesn't fix {pains[0][:80]}, "
                      "the leads that should convert go dark, and the revenue that should be coming in just... isn't.")
    if budget:
        lines.append(f"\nYou mentioned a budget of around {budget}. That's a real priority.")
    if timeline not in ("No urgency stated", None):
        lines.append(f"\nYou mentioned wanting to move within {timeline}.")
    return "\n".join(lines) if lines else "[Develop the cost of inaction based on their stated pain points]"


def _build_modules_section(modules: list[dict], insights: dict) -> str:
    sections = []
    for mod in modules:
        mod_name = mod["module"]
        desc = MODULE_DESCRIPTIONS.get(mod_name, {})
        if not desc:
            continue
        bullets = desc.get("bullets", [])
        mod_section = f"### {mod_name}\n\n**What it solves:**\n{desc.get('solves', '[fill in]')}\n\n**What we'd build:**\n"
        for b in bullets:
            mod_section += f"- {b}\n"
        sections.append(mod_section)
    return "\n".join(sections)


def _build_investment_table(modules: list[dict]) -> str:
    total_build = total_monthly = 0
    rows = []
    for mod in modules:
        name = mod["module"]
        price = MODULE_PRICING.get(name, {"build": 0, "monthly": 0})
        total_build += price["build"]
        total_monthly += price["monthly"]
        rows.append(f"| {name} | {_format_price(price['build'])} | ${price['monthly']:,}/month |")
    header = "| Module | Build | Monthly Retainer |\n|--------|-------|------------------|"
    total_row = f"| **Total** | **{_format_price(total_build)}** | **{_format_price(total_monthly)}/month** |"
    return f"{header}\n" + "\n".join(rows) + f"\n{total_row}"


def _build_proof_section(case_studies: list[dict], modules: list[dict]) -> str:
    if not case_studies:
        return ("**What we've built for similar agencies:**\n\n"
                "Deployed in 48 hours. Then we stay.\n\n"
                "Happy to walk you through what it would look like for your specific situation.")
    sections = []
    for cs in case_studies:
        title = cs.get("title", "Our work")
        result_text = cs.get("result", "")
        outcomes = cs.get("outcomes", [])
        parts = [f"**{title}**"]
        if result_text:
            parts.append(f"**Result:** {result_text}")
        if outcomes:
            parts.append("**The outcome:**")
            for o in outcomes:
                parts.append(f"- **{o['metric']}** — {o['description']}")
        sections.append("\n".join(parts))
    return "\n\n".join(sections)


def build_proposal(insights: dict, output_path: Path | None = None) -> dict:
    """Build a complete markdown proposal from structured insights."""
    template = TEMPLATE_PATH.read_text() if TEMPLATE_PATH.exists() else ""
    if not template:
        return {"status": "error", "message": f"Template not found at {TEMPLATE_PATH}"}

    if VOICE_PATH.exists():
        _log.info(f"[BUILD] Loaded voice guide from {VOICE_PATH}")
    else:
        _log.warning(f"[BUILD] Voice guide not found at {VOICE_PATH}")

    company = insights.get("company") or "[Company]"
    contact_name = insights.get("contact_name") or "[F-Founder Name]"
    date_str = datetime.now(timezone.utc).strftime("%B %d, %Y")
    modules = insights.get("recommended_modules", [])
    icp = insights.get("icp_fit", {})
    case_studies = _match_case_studies(modules)

    if len(modules) >= 3:
        proposed_modules = ["Full Stack"]
    else:
        proposed_modules = [m["module"] for m in modules]

    situation = _build_situation(insights)
    problem = _build_problem(insights)
    approach = ("Syntolabs builds AI ops systems for marketing agencies — outbound, proposals, UGC, reporting, "
                "and content distribution. Not as separate tools. As one integrated system. "
                "We deploy in 48 hours, then we stay and keep building as your business evolves.")
    modules_section = _build_modules_section(modules, insights)
    timeline = "Deployed in 48 hours from contract signing. You see it working before the week is out."
    investment_table = _build_investment_table(modules)
    proof_section = _build_proof_section(case_studies, modules)
    guarantee = ("If after 30 days you're not saving at least 15 hours/month, "
                "I'll give you a full refund. No invoice negotiation, no questions.")
    cal_url = "https://cal.com/rhigden-sonam-sherpa/discovery-call"
    next_steps = (f"If this looks right, book a call and we can get started:\n\n{cal_url}\n\n"
                  "If you want to talk through anything first — I'm around.")

    subs: dict[str, str] = {
        "[COMPANY NAME]": company,
        "[DATE]": date_str,
        "[FOUNDERS NAME]": contact_name,
        "[Founder Name]": contact_name,
        "[MODULE(S)]": " + ".join(proposed_modules) if proposed_modules else "[Module]",
    }

    proposal = template
    for old, new in subs.items():
        proposal = proposal.replace(old, new)
    # Remove remaining placeholders
    proposal = re.sub(r"\n\[.+?\]\n", "\n", proposal)
    proposal = re.sub(r"\[.+?\]", "", proposal)
    proposal = re.sub(r"\n{3,}", "\n\n", proposal)

    if not output_path:
        date_slug = datetime.now(timezone.utc).strftime("%Y%m%d")
        slug = re.sub(r"[^a-z0-9]+", "-", company.lower())
        output_path = DRAFTS_DIR / f"{slug}-{date_slug}.md"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(proposal)

    result = {
        "status": "success", "proposal_path": str(output_path), "company": company,
        "modules": proposed_modules,
        "case_studies_used": [cs.get("title") for cs in case_studies],
        "icp_score": icp.get("score"),
        "total_build": sum(MODULE_PRICING.get(m, {"build": 0})["build"] for m in proposed_modules),
        "total_monthly": sum(MODULE_PRICING.get(m, {"monthly": 0})["monthly"] for m in proposed_modules),
    }
    _log.info(f"[BUILD] saved to {output_path} modules={proposed_modules} icp_score={icp.get('score')}")
    return result


# ══════════════════════════════════════════════════════════════════════════════
# STEP 4: SEND
# ══════════════════════════════════════════════════════════════════════════════

def markdown_to_html(text: str) -> str:
    def _block(md: str) -> str:
        lines = md.split("\n")
        result, in_ul = [], False
        for line in lines:
            stripped = line.strip()
            if not stripped:
                if in_ul:
                    result.append("</ul>")
                    in_ul = False
                result.append("")
                continue
            if stripped.startswith("### "):
                if in_ul:
                    result.append("</ul>"); in_ul = False
                result.append(f"<h3>{stripped[4:]}</h3>")
            elif stripped.startswith("**") and stripped.endswith("**"):
                result.append(f"<p><strong>{stripped[2:-2]}</strong></p>")
            elif stripped.startswith("- ") or stripped.startswith("* "):
                if not in_ul:
                    result.append("<ul>"); in_ul = True
                content = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", stripped[2:])
                result.append(f"  <li>{content}</li>")
            elif stripped.startswith("| "):
                cells = [c.strip().strip("|") for c in stripped.split("|")]
                if all(c.replace("-", "").replace(":", "") == "" for c in cells):
                    continue
                row = "<tr>" + "".join(f"<td>{c}</td>" for c in cells if c) + "</tr>"
                result.append(f"<table border='1' cellpadding='6' style='border-collapse:collapse'>{row}</table>")
            else:
                if in_ul:
                    result.append("</ul>"); in_ul = False
                line_out = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", line)
                result.append(f"<p>{line_out.strip()}</p>")
        if in_ul:
            result.append("</ul>")
        return "\n".join(result)

    sections = re.split(r"(?=^## )", text, re.MULTILINE)
    html_parts = [_block(s) for s in sections if s.strip()]
    body_html = "\n".join(html_parts)
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8">
<style>
  body{{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif;color:#222;line-height:1.6;max-width:680px;margin:0 auto;padding:20px}}
  h2{{color:#111;border-bottom:2px solid #222;padding-bottom:8px;margin-top:32px}}
  h3{{color:#333;margin-top:24px}}
  p{{margin:12px 0}}
  ul{{margin:12px 0;padding-left:24px}}
  li{{margin:6px 0}}
  table{{margin:16px 0}}
  td{{padding:6px 12px;border:1px solid #ddd}}
  hr{{border:none;border-top:1px solid #eee;margin:32px 0}}
  .footer{{margin-top:40px;padding-top:20px;border-top:1px solid #eee;color:#888;font-size:13px}}
</style></head><body>{body_html}<hr><div class="footer">
<strong>Syntolabs</strong> · rhigden@syntolabs.xyz<br><a href="https://cal.com/rhigden-sonam-sherpa/discovery-call">Book a call</a>
</div></body></html>"""


def proposal_to_plaintext(text: str) -> str:
    lines = text.split("\n")
    result = []
    for line in lines:
        stripped = line.strip()
        if not stripped:
            result.append("")
        elif stripped.startswith("### "):
            result.append(f"\n{stripped[4:]}\n{'=' * len(stripped[4:])}")
        elif stripped.startswith("## "):
            result.append(f"\n{stripped[3:]}\n{'─' * len(stripped[3:])}")
        elif stripped.startswith("- "):
            result.append(f"  • {stripped[2:]}")
        elif stripped.startswith("| "):
            cells = [c.strip() for c in stripped.split("|") if c.strip()]
            result.append("  |  ".join(cells))
        else:
            line_out = re.sub(r"\*\*(.+?)\*\*", r"\1", line)
            result.append(line_out.strip())
    return "\n".join(result)


def _load_draft(proposal_id: str) -> tuple[dict, str]:
    p = Path(proposal_id)
    if not p.exists():
        p = DRAFTS_DIR / proposal_id
    content = p.read_text()
    meta: dict[str, Any] = {"source_file": str(p)}
    if m := re.search(r"Proposal — (.+?)(?:\n|$)", content):
        meta["company"] = m.group(1).strip()
    return meta, content


def _find_lead_for_proposal(draft_meta: dict) -> dict | None:
    company = draft_meta.get("company", "")
    if company and company != "[Company]":
        for lead in get_all_leads():
            if lead.get("company", "").lower() == company.lower():
                return lead
    return None


def send_proposal(proposal_id: str, to_email: str | None = None, dry_run: bool | None = None) -> dict:
    """Send a draft proposal to the lead."""
    from email_bud.send import send_email  # lazy to avoid hard env check at import time
    meta, content = _load_draft(proposal_id)
    company = meta.get("company", "your company")
    modules = meta.get("modules", "your proposal")
    subject = f"Proposal for {company} — {modules} Setup"

    lead = _find_lead_for_proposal(meta)
    if not lead and not to_email:
        return {"status": "error",
                "message": f"Could not find lead in CRM for '{company}' and no --to provided."}
    recipient = to_email or lead.get("email", "")
    if not recipient:
        return {"status": "error", "message": "No recipient email found"}
    lead_id = str(lead.get("id")) if lead else None

    html_body = markdown_to_html(content)
    plain_body = proposal_to_plaintext(content)

    effective_dry_run = is_dry_run() if dry_run is None else dry_run
    _log.info(f"[PROPOSAL SEND] {'[DRY RUN] ' if effective_dry_run else ''}to={recipient} subject='{subject}'")

    if effective_dry_run:
        _save_sent_copy(proposal_id, content, recipient, subject)
        return {"status": "dry_run", "subject": subject, "to": recipient,
                "lead_id": lead_id, "proposal_path": meta.get("source_file"),
                "message": "Dry run — email not sent"}

    try:
        result = send_email(to=recipient, subject=subject, body=plain_body,
                           html_body=html_body,
                           idempotency_key=f"proposal-send-{lead_id or uuid.uuid4().hex[:8]}-"
                                          f"{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}")
    except Exception as e:
        _log.error(f"[PROPOSAL SEND] Failed: {e}")
        return {"status": "error", "message": str(e)}

    sent_path = _save_sent_copy(proposal_id, content, recipient, subject)

    if lead_id:
        now = datetime.now(timezone.utc).isoformat()
        update_lead(lead_id, pipeline_stage="Proposal", proposal_sent_at=now,
                    last_stage_change_at=now)
        create_task(task_type="FOLLOW_UP", lead_id=lead_id, email=recipient,
                    name=lead.get("name") if lead else None,
                    company=lead.get("company") if lead else None,
                    note=f"Follow up on proposal sent to {recipient}")

    return {"status": "sent", "subject": subject, "to": recipient, "lead_id": lead_id,
            "proposal_path": meta.get("source_file"), "sent_copy_path": str(sent_path),
            "resend_id": result.get("id") if isinstance(result, dict) else None}


def _save_sent_copy(proposal_id: str, content: str, to: str, subject: str) -> Path:
    slug = re.sub(r"[^a-z0-9]+", "-", subject.lower())
    filename = f"{slug}-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}.md"
    sent_path = SENT_DIR / filename
    header = f"---\nSent to: {to}\nSubject: {subject}\nSent at: {datetime.now(timezone.utc).isoformat()}\n---\n\n"
    sent_path.write_text(header + content)
    _log.info(f"[PROPOSAL SEND] Saved sent copy to {sent_path}")
    return sent_path


# ══════════════════════════════════════════════════════════════════════════════
# PIPELINE ORCHESTRATORS
# ══════════════════════════════════════════════════════════════════════════════

def run_generate(lead_id: str | None, transcript: str | None, notes: str | None,
                 output_path: Path | None = None) -> dict:
    """Full pipeline: extract → assess → build. Returns proposal path."""
    stats = {"processed": 0, "generated": 0, "skipped": 0, "errors": 0}
    lead = None
    if lead_id:
        lead = get_lead_by_id(lead_id)
        if not lead:
            return {"status": "error", "message": f"Lead {lead_id} not found", "stats": stats}

    if transcript:
        p = Path(transcript)
        raw_text = p.read_text() if p.exists() else transcript
    elif notes:
        raw_text = notes
    elif lead:
        raw_text = lead.get("audit_notes", "")
        if not raw_text:
            return {"status": "error", "message": f"No audit_notes for lead {lead_id}", "stats": stats}
    else:
        return {"status": "error", "message": "Provide --transcript, --notes, or --lead-id", "stats": stats}

    insights = extract(raw_text, lead_id=lead_id)
    if insights.get("status") == "error":
        return {"status": "error", "message": insights.get("message"), "stats": stats}
    stats["processed"] += 1

    if lead:
        assessment = assess_lead(lead_id, verbose=False)
        _log.info(f"[GENERATE] lead={lead_id} rec={assessment['recommendation']}")
        if assessment["recommendation"] == "skip":
            stats["skipped"] += 1
            create_task(task_type="FOLLOW_UP", lead_id=lead_id, email=lead.get("email", ""),
                        name=lead.get("name", ""), company=lead.get("company", ""),
                        note=f"ICP mismatch — recommend call first. "
                             f"ICP score: {assessment['scores']['combined_icp_score']}")
            return {"status": "skipped", "lead_id": lead_id, "assessment": assessment,
                    "reason": "ICP mismatch", "stats": stats}

    build_result = build_proposal(insights, output_path)
    if build_result.get("status") == "error":
        return {"status": "error", "message": build_result.get("message"), "stats": stats}
    stats["generated"] += 1

    if lead and not is_dry_run():
        update_lead(lead_id, pipeline_stage="Proposal",
                    proposal_value=str(build_result.get("total_build", 0)),
                    proposed_modules=", ".join(build_result.get("modules", [])))

    return {
        "status": "success", "lead_id": lead_id,
        "proposal_path": build_result["proposal_path"],
        "insights": {"company": insights.get("company"), "contact_name": insights.get("contact_name"),
                     "pain_points": insights.get("pain_points"),
                     "recommended_modules": [m["module"] for m in insights.get("recommended_modules", [])]},
        "build_result": build_result, "stats": stats,
    }


def run_full(lead_id: str | None, transcript: str | None, notes: str | None,
             to_email: str | None = None, dry_run: bool | None = None) -> dict:
    """Complete pipeline: assess → extract → build → send."""
    gen = run_generate(lead_id, transcript, notes)
    if gen.get("status") in ("error", "skipped"):
        return gen

    proposal_path = Path(gen["proposal_path"])
    # Extract filename for send
    proposal_id = proposal_path.name
    if not proposal_path.exists():
        proposal_id = str(proposal_path)

    send_result = send_proposal(proposal_id, to_email=to_email, dry_run=dry_run)
    gen["send_result"] = send_result
    return gen


# ══════════════════════════════════════════════════════════════════════════════
# CLI
# ══════════════════════════════════════════════════════════════════════════════

def _add_common_args(p: argparse.ArgumentParser) -> None:
    p.add_argument("--lead-id", type=int, help="Lead ID from CRM")
    p.add_argument("--transcript", help="Path to transcript file")
    p.add_argument("--notes", help="Raw call notes text")
    p.add_argument("--output", help="Output path for draft proposal")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Syntolabs Proposal Machine — unified proposal pipeline CLI",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    p_assess = sub.add_parser("assess", help="Assess whether a lead is ICP-ready")
    p_assess.add_argument("--lead-id", type=int, required=True)
    p_assess.add_argument("--verbose", action="store_true")

    p_extract = sub.add_parser("extract", help="Extract structured insights from call notes")
    _add_common_args(p_extract)

    p_build = sub.add_parser("build", help="Build a markdown proposal from insights JSON")
    p_build.add_argument("--insights", required=True, help="Path to insights JSON file")
    p_build.add_argument("--output", help="Output path for draft proposal")

    p_generate = sub.add_parser("generate", help="Full pipeline: extract → assess → build")
    _add_common_args(p_generate)

    p_send = sub.add_parser("send", help="Send a draft proposal to the lead")
    p_send.add_argument("--proposal-id", required=True, help="Draft filename from ops/proposals/drafts/")
    p_send.add_argument("--to", help="Override recipient email")
    p_send.add_argument("--dry-run", action="store_true", default=None)

    p_full = sub.add_parser("full", help="Complete pipeline: assess → extract → build → send")
    _add_common_args(p_full)
    p_full.add_argument("--to", help="Override recipient email")
    p_full.add_argument("--dry-run", action="store_true", default=None)

    args = parser.parse_args()
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")

    if args.command == "assess":
        report = assess_lead(str(args.lead_id), verbose=args.verbose)
        print(json.dumps(report, indent=2, default=str))
    elif args.command == "extract":
        text = None
        if args.lead_id:
            lead = get_lead_by_id(str(args.lead_id))
            text = args.notes or (lead.get("audit_notes") if lead else None)
        elif args.transcript:
            p = Path(args.transcript)
            text = p.read_text() if p.exists() else args.transcript
        elif args.notes:
            text = args.notes
        if not text:
            print(json.dumps({"status": "error", "message": "No text provided"}, indent=2))
            sys.exit(1)
        result = extract(text, lead_id=str(args.lead_id) if args.lead_id else None)
        if args.output:
            Path(args.output).write_text(json.dumps(result, indent=2))
        print(json.dumps(result, indent=2, default=str))
    elif args.command == "build":
        insights_path = Path(args.insights)
        if not insights_path.exists():
            _log.error(f"Insights file not found: {insights_path}")
            sys.exit(1)
        insights = json.loads(insights_path.read_text())
        output = Path(args.output) if args.output else None
        result = build_proposal(insights, output)
        print(json.dumps(result, indent=2, default=str))
        if result.get("status") == "error":
            sys.exit(1)
    elif args.command == "generate":
        if args.dry_run is not None:
            os.environ["DRY_RUN"] = "true" if args.dry_run else "false"
        result = run_generate(str(args.lead_id) if args.lead_id else None,
                              args.transcript, args.notes,
                              Path(args.output) if args.output else None)
        print(json.dumps(result, indent=2, default=str))
        if result.get("status") == "error":
            sys.exit(1)
    elif args.command == "send":
        if args.dry_run is not None:
            os.environ["DRY_RUN"] = "true" if args.dry_run else "false"
        result = send_proposal(args.proposal_id, to_email=args.to, dry_run=args.dry_run)
        print(json.dumps(result, indent=2, default=str))
        if result.get("status") == "error":
            sys.exit(1)
    elif args.command == "full":
        if args.dry_run is not None:
            os.environ["DRY_RUN"] = "true" if args.dry_run else "false"
        result = run_full(str(args.lead_id) if args.lead_id else None,
                          args.transcript, args.notes, to_email=args.to, dry_run=args.dry_run)
        print(json.dumps(result, indent=2, default=str))
        if result.get("status") == "error":
            sys.exit(1)


if __name__ == "__main__":
    main()
