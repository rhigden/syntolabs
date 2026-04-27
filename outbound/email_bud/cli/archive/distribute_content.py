#!/usr/bin/env python3
"""
distribute_content.py — Module 5 Step 3: Schedule and Automate Distribution

Takes a content pack from ugc_publish.py (or the content_distribution_pipeline)
and generates a content calendar entry for the next 2 weeks with all formats
scheduled and ready to paste-and-post.

Usage:
    python3 scripts/distribute_content.py --pack "acme-2026-03-29.md"
    python3 scripts/distribute_content.py --pack "acme-2026-03-29.md" --dry-run
    python3 scripts/distribute_content.py --list-packs
"""

import argparse
import logging
import os
import re
import sys
from datetime import date, timedelta
from pathlib import Path

# ── Env bootstrap ─────────────────────────────────────────────────────────────
ROOT = Path(__file__).parent.parent

from dotenv import load_dotenv
load_dotenv(ROOT.parent / ".env")

from email_bud.shared.base import is_dry_run

# ── Logging ───────────────────────────────────────────────────────────────────
LOG_PATH = ROOT / "data" / "distribute_content.log"
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
    handlers=[
        logging.FileHandler(LOG_PATH),
        logging.StreamHandler(sys.stdout),
    ],
)
_log = logging.getLogger("distribute_content")

CONTENT_PACKS  = ROOT.parent / "ops" / "proof-library" / "content-packs"
CALENDAR_DIR   = ROOT.parent / "ops" / "content-calendar"

# ── Helpers ────────────────────────────────────────────────────────────────────

def _parse_pack(path: Path) -> dict:
    """Parse a content pack markdown file into a dict of format → content."""
    if not path.exists():
        raise FileNotFoundError(f"Content pack not found: {path}")
    text = path.read_text()

    # Split sections by ## headings
    raw_sections = re.split(r"\n(?=## )", text)

    formats = {}
    current_key = None
    current_lines = []

    for section in raw_sections:
        m = re.match(r"^## (.+)", section.strip())
        if m:
            # Flush previous
            if current_key:
                formats[current_key] = "\n".join(current_lines).strip()
            title = m.group(1).strip()
            # Map title to format key
            key = _canonical_key(title)
            current_key = key
            current_lines = re.sub(r"^## .+\n", "", section.strip()).splitlines()
        elif current_key:
            current_lines.extend(section.strip().splitlines())

    if current_key:
        formats[current_key] = "\n".join(current_lines).strip()

    # Also attach metadata
    meta = {}
    meta_m = re.search(r"\*\*Created:\*\* (.+)", text)
    if meta_m:
        meta["created"] = meta_m.group(1).strip()
    source_m = re.search(r"\*\*Source:\*\* (.+)", text)
    if source_m:
        meta["source"] = source_m.group(1).strip()

    return {"formats": formats, "meta": meta}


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
        "quote card":             "quote_card",
        "video script":            "video_script",
        "ad copy":                "ad_copy",
        "slack / discord":        "slack_discord",
        "slack discord":          "slack_discord",
        "case study snippet":     "case_study_snippet",
    }
    return key_map.get(title, title.replace(" ", "_"))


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
        # Advance to next Monday
        start_date += timedelta(days=(7 - start_date.weekday()) % 7 or 7)

    lines = [
        f"## Week of {_week_of(start_date)}",
        "",
    ]

    week1_monday = start_date
    week2_monday = week1_monday + timedelta(days=7)

    # Week 1 distribution plan
    week1_plan = [
        (week1_monday, "LinkedIn Post",        "linkedin_post"),
        (week1_monday + timedelta(days=1), "Twitter Thread",  "twitter_thread"),
        (week1_monday + timedelta(days=2), "Instagram Caption", "instagram_caption"),
        (week1_monday + timedelta(days=3), "Email Newsletter Blurb", "email_newsletter"),
        (week1_monday + timedelta(days=4), "Quote Card Copy", "quote_card"),
    ]

    week2_plan = [
        (week2_monday, "LinkedIn Carousel",    "linkedin_carousel"),
        (week2_monday + timedelta(days=1), "Slack / Discord",  "slack_discord"),
        (week2_monday + timedelta(days=2), "Case Study Snippet", "case_study_snippet"),
        (week2_monday + timedelta(days=3), "Ad Copy Variant",   "ad_copy"),
        (week2_monday + timedelta(days=4), "Video Script Outline", "video_script"),
    ]

    def _format_slot(d: date, label: str, key: str) -> str:
        content = formats.get(key, "").strip()
        if not content:
            return f"### {label} ({d.strftime('%a %b %d')})\n_[not available]_\n"
        # For lists (twitter thread, carousel), format nicely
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


def _save_calendar_entry(calendar_text: str, month: str) -> Path:
    """Save the calendar entry to the monthly calendar file."""
    CALENDAR_DIR.mkdir(parents=True, exist_ok=True)
    path = CALENDAR_DIR / f"{month}.md"

    # If the file already exists, append under a "## New Entries" marker
    if path.exists():
        existing = path.read_text()
        # Append after the last top-level heading or at end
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


# ── Run ───────────────────────────────────────────────────────────────────────

def run(pack_name: str | None = None, start_date: date | None = None,
        list_packs: bool = False) -> dict:
    """
    Args:
        pack_name: Filename of the content pack in ops/proof-library/content-packs/.
        start_date: Optional start date for distribution calendar.
        list_packs: Just list available packs without scheduling.

    Returns:
        dict with counts: {processed, scheduled, errors}
    """
    dry = is_dry_run()
    _log.info(f"Starting content distribution  (dry_run={dry})")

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

    # Determine month for calendar filename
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


def main() -> None:
    import argparse
    from datetime import datetime as dt

    parser = argparse.ArgumentParser(
        description="Content distribution scheduler — generate 2-week calendar from content pack"
    )
    parser.add_argument("--pack",       help="Content pack filename (e.g. acme-2026-03-29.md)")
    parser.add_argument("--start-date", help="Start date YYYY-MM-DD (default: next Monday)")
    parser.add_argument("--list-packs", action="store_true",
                        help="List available content packs")
    parser.add_argument("--dry-run",    action="store_true", help="Preview without writing")
    args = parser.parse_args()

    if args.dry_run:
        os.environ["DRY_RUN"] = "true"

    start = None
    if args.start_date:
        try:
            start = dt.strptime(args.start_date, "%Y-%m-%d").date()
        except ValueError:
            print("Invalid --start-date format. Use YYYY-MM-DD.")
            sys.exit(1)

    result = run(pack_name=args.pack, start_date=start, list_packs=args.list_packs)
    print(f"\nSummary: {result}")


if __name__ == "__main__":
    main()
