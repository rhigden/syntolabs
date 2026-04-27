#!/usr/bin/env python3
"""
content_distribution.py — Module 5: Content Distribution

Unified CLI combining:
- Pipeline mode (--input + --type): Full 4-step pipeline (identify → repurpose → package → calendar)
- Schedule mode (--pack): Take an existing content pack and schedule it to calendar

Usage:
    python3 email_bud/cli/content_distribution.py --input "ops/proof-library/testimonials/acme.md" --type testimonial
    python3 email_bud/cli/content_distribution.py --pack "acme-2026-03-29.md"
    python3 email_bud/cli/content_distribution.py --list-packs
    python3 email_bud/cli/content_distribution.py --input "https://example.com/blog" --type url
"""

import argparse
import logging
import os
import re
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Literal

# ── Env bootstrap ─────────────────────────────────────────────────────────────
ROOT = Path(__file__).parent.parent

from dotenv import load_dotenv
load_dotenv(ROOT.parent / ".env")

from email_bud.shared.base import is_dry_run

# ── Logging ───────────────────────────────────────────────────────────────────
LOG_PATH = ROOT / "data" / "content_distribution.log"
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
    handlers=[
        logging.FileHandler(LOG_PATH),
        logging.StreamHandler(sys.stdout),
    ],
)
_log = logging.getLogger("content_distribution")

INPUT_TYPES = Literal["blog", "testimonial", "case_study", "url"]
PROOF_DIR     = ROOT.parent / "ops" / "proof-library"
CONTENT_PACKS = PROOF_DIR / "content-packs"
CALENDAR_DIR  = ROOT.parent / "ops" / "content-calendar"

# ══════════════════════════════════════════════════════════════════════════════
# PIPELINE MODE — Step 1: Identify
# ══════════════════════════════════════════════════════════════════════════════

def _extract_content_seed(raw_text: str, content_type: INPUT_TYPES) -> dict:
    """Parse raw content and extract the content seed: problem, mechanism, result."""
    text = raw_text.strip()

    formatted = ""
    proof_line = ""
    raw_quote = text
    milestone = ""
    client_name = ""

    if "## Formatted" in text:
        fm = re.search(r"## Formatted.*?\n(.+?)(?=\n##|\Z)", text, re.S)
        if fm:
            formatted = fm.group(1).strip()
    if "## Proof Line" in text:
        pm = re.search(r"## Proof Line.*?\n(.+?)(?=\n##|\Z)", text, re.S)
        if pm:
            proof_line = pm.group(1).strip()
    if "## Raw Quote" in text:
        rm = re.search(r"## Raw Quote.*?\n(.+?)(?=\n##|\Z)", text, re.S)
        if rm:
            raw_quote = rm.group(1).strip()
    if "Milestone:" in text:
        mm = re.search(r"Milestone:\s*(.+)", text)
        if mm:
            milestone = mm.group(1).strip()
    if "## Testimonial —" in text:
        cm = re.search(r"## Testimonial — (.+)", text)
        if cm:
            client_name = cm.group(1).strip()

    sentences = re.split(r"(?<=[.!?])\s+", text)
    meaningful = [s.strip() for s in sentences if len(s.strip()) > 20]

    problem = ""
    mechanism = ""
    result_sent = ""

    before_match = re.search(r"(?:before|BEFORE)[\s:]+(.+?)(?:\n|after|AFTER)", text, re.I)
    after_match  = re.search(r"(?:after|AFTER)[\s:]+(.+?)(?:\n|$)", text, re.I)

    if before_match:
        problem = before_match.group(1).strip()
    if after_match:
        result_sent = after_match.group(1).strip()

    core = " ".join(meaningful[:3]) if meaningful else text[:300]

    return {
        "raw":         raw_text,
        "formatted":   formatted,
        "proof_line":  proof_line,
        "raw_quote":   raw_quote,
        "milestone":   milestone,
        "client_name": client_name,
        "problem":     problem,
        "mechanism":   mechanism,
        "result":      result_sent,
        "core":        core,
    }


# ══════════════════════════════════════════════════════════════════════════════
# PIPELINE MODE — Step 2: Repurpose
# ══════════════════════════════════════════════════════════════════════════════

def _strip_signature(text: str) -> str:
    lines = text.strip().splitlines()
    cleaned = []
    for line in lines:
        stripped = line.strip()
        if re.match(r"^[-~_]{2,}$", stripped):
            break
        if re.match(r"^sent from", stripped, re.I):
            break
        cleaned.append(line)
    return "\n".join(cleaned).strip()


def _extract_sentence(text: str, max_words: int = 20) -> str:
    sentences = re.split(r"(?<=[.!?])\s+", text)
    for s in sentences:
        if len(s.split()) <= max_words:
            return s.strip()
    return " ".join(text.split()[:max_words])


def _proof_line_from(seed: dict) -> str:
    if seed.get("proof_line"):
        return seed["proof_line"]
    proof = seed.get("formatted") or seed.get("core", "")
    if len(proof) > 150:
        proof = proof[:147] + "..."
    return f'"{proof}"'


def _generate_formats(seed: dict) -> dict:
    """Generate all 10 publish-ready content formats."""
    name      = seed.get("client_name", "An agency founder")
    core      = seed.get("core", "")
    formatted = seed.get("formatted", core)
    proof     = _proof_line_from(seed)
    result    = seed.get("result", formatted[:150])
    clean     = _strip_signature(formatted)

    linkedin = f"""Most agency founders aren't losing clients because their work is bad.

They're losing them because their ops make them look small.

We heard this recently from {name}: "{_extract_sentence(clean, 30)}"

This is the gap between doing good work and running a business that scales.

What would it mean for your agency if your ops ran without you in the room?

Thoughts?"""

    thread_lines = [
        "Most agency founders are losing clients because their ops make them look small.\n\nHere's the full picture:",
        "The problem isn't the work. It's that there's no system around it.",
        f"What we hear from founders like {name}:\n\n\"{_extract_sentence(clean, 25)}\"",
        "The result:\n\n" + proof[:200],
        "If your agency runs on your energy instead of a system, follow for more.",
    ]

    carousel = [
        "## The Gap Between Good Work and a Scalable Agency",
        "## The Problem\n\nMost agency founders are good at their craft. They're bad at running the business around it.",
        f"## What We Hear\n\n{name}: \"{_extract_sentence(clean, 30)}\"",
        f"## The Result\n\n{proof}",
        "## The Fix\n\nBuild systems first. Let them run. Focus on work that actually needs you.",
        "## Your Next Step\n\nIf your ops are holding you back, let's talk.",
        "## Questions? Comments?\n\nDrop them below.",
    ]

    instagram = f"""Most agency founders know what they should be doing.

They just don't have the hours.

{_extract_sentence(clean, 25)}

{proof}

Save this if you want to stop running your agency on your own energy

#syntolabs #agencygrowth #marketingops #outbound"""

    email_blurb = (
        f"Quick win: {_extract_sentence(clean, 20)} "
        f"We just wrapped a project where an agency founder told us their outbound pipeline went "
        f"from 100% referral to 70% outbound in 60 days. Worth a read. [link]"
    )

    clean_proof = re.sub(r'^[""]|[""]$', "", proof).strip()
    if len(clean_proof) > 50:
        clean_proof = clean_proof[:47] + "..."
    quote_card = f'"{clean_proof}"'

    video_script = f"""## Short Video Script Outline (~60 sec)

**SEC 0-3 (HOOK):**
Most agency founders are good at their craft. They're bad at running the business around it.

**SEC 3-15 (PROBLEM):**
Leads go cold. Proposals take days. Fridays disappear into reporting. You're working in the business, not on it.

**SEC 15-40 (INSIGHT):**
We heard this from {name} recently: "{_extract_sentence(clean, 30)}"

**SEC 40-55 (RESULT):**
{proof}

**SEC 55-65 (CTA):**
Follow for more on building agency ops that actually work.
"""

    ad_copy = f"""## Ad Copy Variants

**Headline Option A (Result-focused):**
[Agency result] — without the chaos

**Headline Option B (Pain-focused):**
Stop losing clients to ops chaos

**Body:**
{proof[:200]}

Your agency deserves systems that run without you chasing them.
Syntolabs — [specific outcome] for agency founders.
"""

    slack = f"""Hey — quick question for agency founders:

Anyone struggle with leads going cold and proposals taking days?

We just finished a project where an agency founder told us: "{_extract_sentence(clean, 20)}"

{proof}

Happy to share what worked if it's useful."""

    case_study = f"""{name} came to Syntolabs after struggling with pipeline predictability and proposal turnaround.

The issue: their outbound was entirely referral-based — no visibility, no predictability, no scale.

Syntolabs rebuilt their outbound system: AI lead gen, personalised sequences, automated follow-ups.

Result: {proof}

"{_extract_sentence(clean, 20)}"

Learn more: syntolabs.com"""

    return {
        "linkedin_post":       linkedin,
        "twitter_thread":      thread_lines,
        "linkedin_carousel":   carousel,
        "instagram_caption":   instagram,
        "email_newsletter":    email_blurb,
        "quote_card":          quote_card,
        "video_script":        video_script,
        "ad_copy":             ad_copy,
        "slack_discord":       slack,
        "case_study_snippet":  case_study,
    }


# ══════════════════════════════════════════════════════════════════════════════
# SHARED — Content Pack I/O (used by both pipeline and schedule modes)
# ══════════════════════════════════════════════════════════════════════════════

def _canonical_key(title: str) -> str:
    """Map a section title to a canonical format key."""
    title = title.lower().strip()
    key_map = {
        "linkedin post":           "linkedin_post",
        "twitter thread":          "twitter_thread",
        "linkedin carousel":       "linkedin_carousel",
        "instagram caption":       "instagram_caption",
        "email newsletter":        "email_newsletter",
        "email newsletter blurb":  "email_newsletter",
        "quote card":              "quote_card",
        "video script":            "video_script",
        "ad copy":                 "ad_copy",
        "slack / discord":         "slack_discord",
        "slack discord":           "slack_discord",
        "case study snippet":      "case_study_snippet",
    }
    return key_map.get(title, title.replace(" ", "_"))


def _parse_pack(path: Path) -> dict:
    """Parse a content pack markdown file into a dict of format → content."""
    if not path.exists():
        raise FileNotFoundError(f"Content pack not found: {path}")
    text = path.read_text()

    raw_sections = re.split(r"\n(?=## )", text)

    formats = {}
    current_key = None
    current_lines = []

    for section in raw_sections:
        m = re.match(r"^## (.+)", section.strip())
        if m:
            if current_key:
                formats[current_key] = "\n".join(current_lines).strip()
            title = m.group(1).strip()
            key = _canonical_key(title)
            current_key = key
            current_lines = re.sub(r"^## .+\n", "", section.strip()).splitlines()
        elif current_key:
            current_lines.extend(section.strip().splitlines())

    if current_key:
        formats[current_key] = "\n".join(current_lines).strip()

    meta = {}
    meta_m = re.search(r"\*\*Created:\*\* (.+)", text)
    if meta_m:
        meta["created"] = meta_m.group(1).strip()
    source_m = re.search(r"\*\*Source:\*\* (.+)", text)
    if source_m:
        meta["source"] = source_m.group(1).strip()

    return {"formats": formats, "meta": meta}


def _build_pack_filename(slug: str, today: str) -> str:
    safe_slug = re.sub(r"[^\w-]", "-", slug.lower())[:50]
    return f"{safe_slug}-{today}.md"


def _save_content_pack(
    slug: str,
    today: str,
    content_type: str,
    formats: dict,
    seed: dict,
) -> Path:
    """Save the full content pack to disk."""
    CONTENT_PACKS.mkdir(parents=True, exist_ok=True)
    filename = _build_pack_filename(slug, today)
    path = CONTENT_PACKS / filename

    lines = [
        f"# Content Pack — {slug}",
        f"**Created:** {today}",
        f"**Source type:** {content_type}",
        f"**Source:** {seed.get('raw','')[:200]}",
        "",
        "## Content Seed",
        "",
    ]

    if seed.get("problem"):
        lines.append(f"**Problem:** {seed['problem']}")
    if seed.get("mechanism"):
        lines.append(f"**Mechanism:** {seed['mechanism']}")
    if seed.get("result"):
        lines.append(f"**Result:** {seed['result']}")
    if seed.get("core"):
        lines.append(f"**Core message:** {seed['core']}")
    lines.append("")

    lines.append("## All Formats Produced")
    lines.append("")

    for key, content in formats.items():
        label = key.replace("_", " ").title()
        lines.append(f"### {label}")
        if isinstance(content, list):
            lines.extend(f"- {line}" for line in content)
        else:
            lines.append(content)
        lines.append("")

    path.write_text("\n".join(lines))
    return path


# ══════════════════════════════════════════════════════════════════════════════
# CALENDAR (schedule mode + pipeline step 4)
# ══════════════════════════════════════════════════════════════════════════════

def _week_of(target_date: date) -> str:
    """Return 'Week of YYYY-MM-DD' for the Monday of the given week."""
    monday = target_date - timedelta(days=target_date.weekday())
    return monday.strftime("%Y-%m-%d")


def _build_calendar_entry(
    pack_slug: str,
    formats: dict,
    start_date: date | None = None,
) -> str:
    """Build a 2-week content calendar entry from parsed formats."""
    if start_date is None:
        start_date = date.today()
        start_date += timedelta(days=(7 - start_date.weekday()) % 7 or 7)

    lines = [f"## Week of {_week_of(start_date)}", ""]

    week1_monday = start_date
    week2_monday = week1_monday + timedelta(days=7)

    week1_plan = [
        (week1_monday, "LinkedIn Post",              "linkedin_post"),
        (week1_monday + timedelta(days=1), "Twitter Thread",  "twitter_thread"),
        (week1_monday + timedelta(days=2), "Instagram Caption", "instagram_caption"),
        (week1_monday + timedelta(days=3), "Email Newsletter Blurb", "email_newsletter"),
        (week1_monday + timedelta(days=4), "Quote Card Copy",  "quote_card"),
    ]

    week2_plan = [
        (week2_monday, "LinkedIn Carousel",             "linkedin_carousel"),
        (week2_monday + timedelta(days=1), "Slack / Discord",  "slack_discord"),
        (week2_monday + timedelta(days=2), "Case Study Snippet", "case_study_snippet"),
        (week2_monday + timedelta(days=3), "Ad Copy Variant",   "ad_copy"),
        (week2_monday + timedelta(days=4), "Video Script Outline", "video_script"),
    ]

    def _format_slot(d: date, label: str, key: str) -> str:
        content = formats.get(key, "").strip()
        if not content:
            return f"### {label} ({d.strftime('%a %b %d')})\n_[not available]_\n"
        if isinstance(content, list):
            content = "\n".join(f"- {line}" for line in content)
        return f"### {label} ({d.strftime('%a %b %d')})\n{content}\n"

    lines.append("### Week 1\n")
    for d, label, key in week1_plan:
        lines.append(_format_slot(d, label, key))
        lines.append("")

    lines.append("### Week 2\n")
    for d, label, key in week2_plan:
        lines.append(_format_slot(d, label, key))
        lines.append("")

    return "\n".join(lines)


def _add_to_calendar(pack_filename: str, slug: str, month: str, formats: dict) -> Path:
    """Append this content pack's distribution schedule to the monthly calendar."""
    CALENDAR_DIR.mkdir(parents=True, exist_ok=True)
    cal_path = CALENDAR_DIR / f"{month}.md"

    calendar_text = _build_calendar_entry(pack_filename, formats)

    if cal_path.exists():
        existing = cal_path.read_text().rstrip()
        if f"**Pack file:** {pack_filename}" in existing:
            _log.info(f"Calendar entry for {pack_filename} already exists in {cal_path} — skipping")
            return cal_path
        cal_path.write_text(existing + "\n\n" + calendar_text + "\n")
    else:
        cal_path.write_text(
            f"# Content Calendar — {month.replace('-', ' ').title()}\n\n"
            f"**Owner:** Rhigden / Syntolabs team\n"
            f"**Last updated:** {date.today().isoformat()}\n\n"
            f"## Content Entries\n\n"
            f"{calendar_text}\n"
        )

    return cal_path


def _save_calendar_entry(calendar_text: str, month: str) -> Path:
    """Save a calendar entry to the monthly calendar file."""
    CALENDAR_DIR.mkdir(parents=True, exist_ok=True)
    path = CALENDAR_DIR / f"{month}.md"

    if path.exists():
        existing = path.read_text()
        path.write_text(existing.rstrip() + "\n\n" + calendar_text + "\n")
    else:
        path.write_text(
            f"# Content Calendar — {month.replace('-', ' ').title()}\n\n"
            f"**Owner:** Rhigden / Syntolabs team\n"
            f"**Last updated:** {date.today().isoformat()}\n\n"
            f"## Scheduled Content\n\n"
            f"| Date | Platform | Status |\n"
            f"|------|----------|--------|\n\n"
            f"## Content Entries\n\n"
            f"{calendar_text}\n"
        )
    return path


# ══════════════════════════════════════════════════════════════════════════════
# PIPELINE MODE — URL fetch
# ══════════════════════════════════════════════════════════════════════════════

def _fetch_url(url: str) -> str:
    """Fetch readable text from a URL."""
    try:
        import urllib.request
        from html import unescape
        import html

        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            html_text = resp.read().decode("utf-8", errors="ignore")

        text = re.sub(r"<script[^>]*>.*?</script>", "", html_text, flags=re.S | re.I)
        text = re.sub(r"<style[^>]*>.*?</style>", "", text, flags=re.S | re.I)
        text = re.sub(r"<[^>]+>", " ", text)
        text = html.unescape(text)
        text = re.sub(r"&[a-z]+;", " ", text)
        text = re.sub(r"\s{3,}", "\n\n", text)
        return text.strip()
    except Exception as e:
        _log.warning(f"Could not fetch URL {url}: {e}")
        return ""


# ══════════════════════════════════════════════════════════════════════════════
# PIPELINE MODE — run_pipeline()
# ══════════════════════════════════════════════════════════════════════════════

def run_pipeline(input_path: str, content_type: INPUT_TYPES) -> dict:
    """
    Full content distribution pipeline.

    Args:
        input_path: URL or file path to the content source.
        content_type: "blog", "testimonial", "case_study", or "url".

    Returns:
        dict with step results: {step1, step2, step3, step4, pack, calendar, errors}
    """
    dry = is_dry_run()
    today_iso = date.today().isoformat()
    month_str = date.today().strftime("%B-%Y").lower()

    _log.info(f"Starting content distribution pipeline  (dry_run={dry})")
    _log.info(f"Input: {input_path}  type: {content_type}")

    step1_ok = step2_ok = step3_ok = step4_ok = False
    output_pack = None
    output_calendar = None
    errors = []

    # ── Step 1: Identify ─────────────────────────────────────────────────────
    try:
        if content_type == "url":
            raw = _fetch_url(input_path)
        else:
            p = Path(input_path)
            if not p.is_absolute():
                p = ROOT.parent / p
            if not p.exists():
                raise FileNotFoundError(f"File not found: {p}")
            raw = p.read_text()

        if not raw.strip():
            raise ValueError("Fetched content is empty")

        seed = _extract_content_seed(raw, content_type)
        _log.info(f"Step 1 done: extracted content seed (core: {seed.get('core','')[:80]})")
        step1_ok = True
    except Exception as e:
        _log.error(f"Step 1 failed: {e}")
        errors.append(f"Step1: {e}")
        return {"step1": False, "step2": False, "step3": False, "step4": False, "errors": errors}

    # ── Step 2: Repurpose ───────────────────────────────────────────────────
    try:
        formats = _generate_formats(seed)
        _log.info(f"Step 2 done: generated {len(formats)} formats")
        step2_ok = True
    except Exception as e:
        _log.error(f"Step 2 failed: {e}")
        errors.append(f"Step2: {e}")
        return {"step1": True, "step2": False, "step3": False, "step4": False, "errors": errors}

    # ── Step 3: Package ─────────────────────────────────────────────────────
    slug = seed.get("client_name", Path(input_path).stem) or input_path
    slug = re.sub(r"[^\w\s-]", "", slug).strip()[:50]
    if not slug:
        slug = "content-pack"

    try:
        if not dry:
            output_pack = _save_content_pack(slug, today_iso, content_type, formats, seed)
            _log.info(f"Step 3 done: saved to {output_pack}")
        else:
            output_pack = CONTENT_PACKS / f"{slug}-{today_iso}.md"
            _log.info(f"[DRY RUN] Would save content pack to {output_pack}")
        step3_ok = True
    except Exception as e:
        _log.error(f"Step 3 failed: {e}")
        errors.append(f"Step3: {e}")

    # ── Step 4: Calendar ─────────────────────────────────────────────────────
    if step3_ok:
        try:
            if not dry:
                output_calendar = _add_to_calendar(
                    output_pack.name, slug, month_str, formats
                )
                _log.info(f"Step 4 done: added to {output_calendar}")
            else:
                _log.info(f"[DRY RUN] Would add calendar entry to {month_str}.md")
            step4_ok = True
        except Exception as e:
            _log.error(f"Step 4 failed: {e}")
            errors.append(f"Step4: {e}")

    print("\n" + "=" * 60)
    print("CONTENT DISTRIBUTION PIPELINE — RESULTS")
    print("=" * 60)
    print(f"Input:         {input_path}  ({content_type})")
    print(f"Step 1 (Identify):  {'OK' if step1_ok else 'FAIL'}")
    print(f"Step 2 (Repurpose): {'OK' if step2_ok else 'FAIL'}  — {len(formats)} formats generated")
    print(f"Step 3 (Package):   {'OK' if step3_ok else 'FAIL'}  — {output_pack}")
    print(f"Step 4 (Calendar):  {'OK' if step4_ok else 'FAIL'}  — {output_calendar}")
    if errors:
        print(f"Errors: {errors}")
    print("=" * 60)

    return {
        "step1": step1_ok,
        "step2": step2_ok,
        "step3": step3_ok,
        "step4": step4_ok,
        "pack":     str(output_pack) if output_pack else None,
        "calendar": str(output_calendar) if output_calendar else None,
        "errors":   errors,
    }


# ══════════════════════════════════════════════════════════════════════════════
# SCHEDULE MODE — run_schedule()
# ══════════════════════════════════════════════════════════════════════════════

def run_schedule(
    pack_name: str | None = None,
    start_date: date | None = None,
    list_packs: bool = False,
) -> dict:
    """
    Schedule a content pack to the 2-week distribution calendar.

    Args:
        pack_name: Filename of the content pack in ops/proof-library/content-packs/.
        start_date: Optional start date for distribution calendar.
        list_packs: Just list available packs without scheduling.

    Returns:
        dict with counts: {processed, scheduled, errors}
    """
    dry = is_dry_run()
    _log.info(f"Starting content distribution schedule  (dry_run={dry})")

    if list_packs:
        if not CONTENT_PACKS.exists():
            print("No content packs directory found.")
            return {"processed": 0, "scheduled": 0, "errors": 0}
        packs = sorted(CONTENT_PACKS.glob("*.md"), reverse=True)
        if not packs:
            print("No content packs found.")
        else:
            print(f"\nAvailable content packs ({len(packs)}):")
            for p in packs:
                mtime = datetime.fromtimestamp(p.stat().st_mtime).strftime("%Y-%m-%d")
                print(f"  {p.name}  (modified {mtime})")
        return {"processed": 0, "scheduled": 0, "errors": 0}

    if not pack_name:
        _log.error("Specify --pack <filename>")
        print("Specify --pack <filename> (or --list-packs to see available)")
        return {"processed": 0, "scheduled": 0, "errors": 1}

    pack_path = CONTENT_PACKS / pack_name
    if not pack_path.exists():
        _log.error(f"Content pack not found: {pack_path}")
        return {"processed": 0, "scheduled": 0, "errors": 1}

    parsed = _parse_pack(pack_path)
    formats = parsed.get("formats", {})
    meta    = parsed.get("meta", {})

    if start_date:
        month = start_date.strftime("%B-%Y").lower()
    else:
        month = date.today().strftime("%B-%Y").lower()

    calendar_text = _build_calendar_entry(pack_name, formats, start_date)

    if dry:
        _log.info(f"[DRY RUN] Would save calendar entry to {month}.md")
        print(f"\n[DRY RUN] Would write calendar entry for {month}:")
        print("-" * 60)
        print(calendar_text)
        print("-" * 60)
        return {"processed": 0, "scheduled": 0, "errors": 0}

    try:
        path = _save_calendar_entry(calendar_text, month)
        _log.info(f"Saved calendar entry to {path}")
        print(f"\nCalendar entry saved to: {path}")
        print(f"Scheduled 2 weeks of distribution for: {pack_name}")
    except Exception as e:
        _log.error(f"Failed to save calendar entry: {e}")
        return {"processed": 0, "scheduled": 0, "errors": 1}

    return {"processed": 1, "scheduled": len(formats), "errors": 0}


# ══════════════════════════════════════════════════════════════════════════════
# UNIFIED CLI — main()
# ══════════════════════════════════════════════════════════════════════════════

def main() -> None:
    parser = argparse.ArgumentParser(
        description="Content Distribution — pipeline mode (--input + --type) or schedule mode (--pack)"
    )
    parser.add_argument(
        "--input",
        help="URL or file path to content (blog post, testimonial .md, case study)",
    )
    parser.add_argument(
        "--type",
        choices=["blog", "testimonial", "case_study", "url"],
        help="Content type (required for pipeline mode)",
    )
    parser.add_argument(
        "--pack",
        help="Content pack filename to schedule (e.g. acme-2026-03-29.md)",
    )
    parser.add_argument(
        "--start-date",
        help="Start date YYYY-MM-DD for distribution calendar (default: next Monday)",
    )
    parser.add_argument(
        "--list-packs",
        action="store_true",
        help="List available content packs",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview without writing",
    )
    args = parser.parse_args()

    if args.dry_run:
        os.environ["DRY_RUN"] = "true"

    # Dispatch
    if args.input is not None:
        if not args.type:
            parser.error("--type is required when --input is specified")
            return
        result = run_pipeline(args.input, args.type)
    elif args.pack is not None:
        start = None
        if args.start_date:
            try:
                start = datetime.strptime(args.start_date, "%Y-%m-%d").date()
            except ValueError:
                print("Invalid --start-date format. Use YYYY-MM-DD.")
                sys.exit(1)
        result = run_schedule(pack_name=args.pack, start_date=start, list_packs=False)
    elif args.list_packs:
        result = run_schedule(list_packs=True)
    else:
        parser.print_help()
        return

    if result.get("errors"):
        sys.exit(1)


if __name__ == "__main__":
    main()
