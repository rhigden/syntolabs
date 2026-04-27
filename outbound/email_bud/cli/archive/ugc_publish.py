#!/usr/bin/env python3
"""
ugc_publish.py — Module 3 Steps 3-5: Approve, Repurpose, and Update Proof Library

Approves a received testimonial, generates all 10 content formats,
saves the content pack, and marks the lead as published.

Usage:
    python3 scripts/ugc_publish.py --lead-id 42
    python3 scripts/ugc_publish.py --lead-id 42 --dry-run
    python3 scripts/ugc_publish.py --list                          # show received testimonials
"""

import argparse
import logging
import re
import sys
from datetime import date
from pathlib import Path

# ── Env bootstrap ─────────────────────────────────────────────────────────────
ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
import os
os.chdir(ROOT)

from dotenv import load_dotenv
load_dotenv()

from email_bud.data import get_all_leads, update_lead
from email_bud.shared.base import is_dry_run

# ── Logging ───────────────────────────────────────────────────────────────────
LOG_PATH = ROOT / "data" / "ugc_publish.log"
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
    handlers=[
        logging.FileHandler(LOG_PATH),
        logging.StreamHandler(sys.stdout),
    ],
)
_log = logging.getLogger("ugc_publish")

PROOF_DIR      = ROOT / "ops" / "proof-library"
CONTENT_PACKS  = PROOF_DIR / "content-packs"
TESTIMONIALS   = PROOF_DIR / "testimonials"

# ── Content generators ─────────────────────────────────────────────────────────

def _slug(text: str) -> str:
    """Make a URL-safe slug from arbitrary text."""
    text = text.lower().strip()
    text = re.sub(r"[^\w\s-]", "", text)
    text = re.sub(r"[\s_-]+", "-", text)
    return text[:60]


def _strip_signature(text: str) -> str:
    """Remove trailing email sig from a block of text."""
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
    """Pull the first sentence up to max_words."""
    sentences = re.split(r"(?<=[.!?])\s+", text)
    for s in sentences:
        if len(s.split()) <= max_words:
            return s.strip()
    return " ".join(text.split()[:max_words])


def _linkedin_post(testimonial: dict) -> str:
    """
    Generate a long-form LinkedIn post.
    No emoji. Hook is first line. Ends with a question.
    """
    name     = testimonial.get("name", "A founder")
    company  = testimonial.get("company", "their agency")
    result   = testimonial.get("formatted", testimonial.get("raw", ""))
    milestone = testimonial.get("milestone", "a milestone")

    return f"""The moment an agency founder knew their ops were finally working:

{_strip_signature(result)}

{name} told us about their experience working with Syntolabs — {milestone}.

This is the kind of result that changes how you run your week.

What would it mean for your agency if your ops ran without you in the room?

Thoughts?"""


def _twitter_thread(testimonial: dict) -> list[str]:
    """
    Generate a 3-5 tweet thread.
    First tweet is hook. Each tweet is one idea. Ends with CTA to follow.
    """
    name    = testimonial.get("name", "A founder")
    result  = _strip_signature(testimonial.get("formatted", testimonial.get("raw", "")))
    proof   = testimonial.get("proof_line", result[:200])

    thread = [
        f"Most agency founders are losing clients because their ops make them look small.\n\nHere's what that actually looks like — and how it changes:",
        f"What we heard from {name} after we rebuilt their outbound system:\n\n\"{_extract_sentence(result)}\"\n\nThat's the moment ops becomes a competitive advantage.",
        f"The gap between doing good client work and running a business that scales:\n\nGood work = your team is busy.\nGood ops  = your pipeline fills without you chasing it.",
        f"Specific results from real clients:\n\n{proof}\n\nNo case studies on a website. Just leads followed up, proposals sent, and time given back.",
        f"If your agency runs on your energy instead of a system, let's talk.",
    ]
    return thread


def _linkedin_carousel(testimonial: dict) -> list[str]:
    """Generate 5-7 slides as a list of markdown strings."""
    result  = _strip_signature(testimonial.get("formatted", ""))
    proof   = testimonial.get("proof_line", result[:150])
    slides = [
        "## The Agency Ops Gap\n\nWhy doing good work isn't enough",
        "## The Problem\n\nMost agency founders are good at their craft. They're terrible at running the business *around* it.",
        "## The Real Cost\n\nLeads go cold. Proposals take days. Content never ships. Fridays disappear into reporting.",
        "## What Actually Changes\n\n\"{}\"".format(result[:200]),
        "## The Fix\n\nBuild the system first. Let it run. Focus on the work that needs you.",
        "## The Result\n\n\"{}\"\n\nThat's what Syntolabs delivers.".format(proof),
        "## Ready to close the gap?\n\nDMs open — let's talk about what's standing between you and a pipeline you don't have to chase.",
    ]
    return slides


def _instagram_caption(testimonial: dict) -> str:
    """Generate an Instagram caption. Conversational, emoji strategically, hashtags at end."""
    result   = _strip_signature(testimonial.get("formatted", ""))
    proof    = testimonial.get("proof_line", "")
    name     = testimonial.get("name", "An agency founder")

    return f"""Most agency founders know what they should be doing.

They just don't have the hours.

{_extract_sentence(result, 25)}

{proof}

Save this if you want to stop running your agency on your own energy 💪

#syntolabs #agencygrowth #marketingops #outbound #leaddgeneration"""


def _email_newsletter_blurb(testimonial: dict) -> str:
    """Generate an 80-150 char newsletter blurb."""
    result = _strip_signature(testimonial.get("formatted", ""))
    short  = _extract_sentence(result, 15)
    return (
        f"Quick win this week: {short} "
        f"We just wrapped a project where an agency founder told us their pipeline went from referral-only to "
        f"70% outbound in 60 days. The details are worth a read. [link]"
    )


def _quote_card(testimonial: dict) -> str:
    """Generate a 20-50 char quote for a graphic."""
    proof = testimonial.get("proof_line", "")
    # Strip quotes if present
    clean = re.sub(r'^[""]|[""]$', "", proof)
    if len(clean) > 50:
        clean = clean[:47] + "..."
    return f'"{clean}"'


def _video_script(testimonial: dict) -> str:
    """Generate a ~60-second video script outline."""
    result  = _strip_signature(testimonial.get("formatted", ""))
    proof   = testimonial.get("proof_line", "")
    name    = testimonial.get("name", "A founder")

    return """## Short Video Script Outline (~60 sec)

**SEC 0-3 (HOOK):**
Most agency founders are good at their craft and terrible at running the business.

**SEC 3-15 (PROBLEM):**
Leads go cold. Proposals take days. Content never ships. You're working in the business, not on it.

**SEC 15-40 (INSIGHT):**
We heard this from {} recently: "{}"

**SEC 40-55 (RESULT):**
That's what happens when ops run on a system instead of your energy.

**SEC 55-65 (CTA):**
Follow for more on building agency ops that actually work.
""".format(name, proof)


def _ad_copy(testimonial: dict) -> str:
    """Generate ad copy variants (headline + body)."""
    proof  = testimonial.get("proof_line", "")
    result = _strip_signature(testimonial.get("formatted", ""))

    return """## Ad Copy Variants

**Headline Option A (Result-focused):**
[Agency result] — without the chaos

**Headline Option B (Pain-focused):**
Stop losing clients to ops chaos

**Body:**
"{}"

Your agency deserves systems that run without you chasing them.
Syntolabs — [specific outcome] for agency founders.
""".format(proof[:200])


def _slack_discord(testimonial: dict) -> str:
    """Generate a Slack/Discord community message."""
    proof  = testimonial.get("proof_line", "")
    result = _strip_signature(testimonial.get("formatted", ""))

    return f"""Hey — quick question for agency founders:

Anyone struggle with proposals taking forever and leads going cold?

We just finished an outbound rebuild for an agency. They went from 100% referral pipeline to 70% outbound in 60 days.

{_extract_sentence(result, 20)}

Happy to share what worked if it's useful."""


def _case_study_snippet(testimonial: dict) -> str:
    """Generate a 50-100 word case study snippet."""
    name     = testimonial.get("name", "An agency founder")
    company  = testimonial.get("company", "")
    milestone = testimonial.get("milestone", "their project")
    result   = _strip_signature(testimonial.get("formatted", ""))
    proof    = testimonial.get("proof_line", "")

    return f"""{name} of {company} came to Syntolabs after struggling with pipeline predictability and proposal turnaround.

The issue: their outbound was entirely referral-based — no visibility, no predictability, no scale.

Syntolabs rebuilt their outbound system across [timeframe]: AI lead gen, personalised email sequences, and automated follow-ups.

Result: {proof}

"{_extract_sentence(result, 20)}"

Learn more: syntolabs.com"""


def _generate_all_formats(testimonial: dict) -> dict:
    """Return all 10 formats keyed by name."""
    return {
        "linkedin_post":       _linkedin_post(testimonial),
        "twitter_thread":      _twitter_thread(testimonial),
        "linkedin_carousel":   _linkedin_carousel(testimonial),
        "instagram_caption":   _instagram_caption(testimonial),
        "email_newsletter":    _email_newsletter_blurb(testimonial),
        "quote_card":          _quote_card(testimonial),
        "video_script":        _video_script(testimonial),
        "ad_copy":             _ad_copy(testimonial),
        "slack_discord":       _slack_discord(testimonial),
        "case_study_snippet":  _case_study_snippet(testimonial),
    }


def _load_testimonial_file(path: Path) -> dict | None:
    """Load a testimonial .md file and return parsed fields."""
    if not path.exists():
        return None
    text = path.read_text()
    out = {"raw": text, "formatted": "", "proof_line": "", "milestone": "", "name": "", "company": ""}
    sections = re.split(r"\n(?=## )", text)
    for section in sections:
        if section.startswith("## Raw Quote"):
            out["raw"] = re.sub(r"## Raw Quote\n", "", section).strip()
        elif section.startswith("## Formatted"):
            out["formatted"] = re.sub(r"## Formatted.*?\n", "", section).strip()
        elif section.startswith("## Proof Line"):
            out["proof_line"] = re.sub(r"## Proof Line.*?\n", "", section).strip()
        elif section.startswith("## Testimonial"):
            # Extract company from "## Testimonial — [Company]"
            m = re.search(r"## Testimonial — (.+)", section)
            if m:
                out["company"] = m.group(1).strip()
        elif section.startswith("Milestone:"):
            m = re.search(r"Milestone:\s*(.+)", section)
            if m:
                out["milestone"] = m.group(1).strip()
    return out


def _format_content_pack(
    company: str,
    today: str,
    formats: dict,
    testimonial: dict,
) -> str:
    """Build the full content pack markdown."""
    def _fmt(v: list) -> str:
        if isinstance(v, list):
            return "\n".join(f"- {line}" for line in v)
        return str(v)

    def _section(title: str, body: str | list) -> str:
        if isinstance(body, list):
            body = _fmt(body)
        return f"## {title}\n{body}\n"

    sections = [
        f"# Content Pack — {company}",
        f"**Created:** {today}",
        f"**Source:** Testimonial (UGC Module 3)",
        f"**Status:** Published",
        "",
        "## Source Testimonial",
        f"**Milestone:** {testimonial.get('milestone', '')}",
        f"**Formatted quote:** {testimonial.get('formatted', '')}",
        f"**Proof line:** {testimonial.get('proof_line', '')}",
        "",
    ]

    sections.append("## All Formats Produced")
    for name, content in formats.items():
        sections.append(f"### {name.replace('_', ' ').title()}")
        if isinstance(content, list):
            sections.append("\n".join(str(i) for i in content))
        else:
            sections.append(str(content))
        sections.append("")

    return "\n".join(sections)


# ── Run ───────────────────────────────────────────────────────────────────────

def run(lead_id: str | None = None, list_received: bool = False) -> dict:
    """
    Args:
        lead_id: Approve and repurpose this lead's testimonial.
        list_received: Show all leads with testimonial_status == 'received'.

    Returns:
        dict with counts: {processed, skipped, errors}
    """
    dry = is_dry_run()
    _log.info(f"Starting UGC publish  (dry_run={dry})")

    processed = 0
    skipped   = 0
    errors    = 0
    today_iso = date.today().isoformat()

    # ── List mode ────────────────────────────────────────────────────────────
    if list_received:
        candidates = [
            l for l in get_all_leads()
            if l.get("testimonial_status") == "received"
        ]
        if not candidates:
            print("No received testimonials pending approval.")
        else:
            print(f"\nReceived testimonials pending approval ({len(candidates)}):")
            for l in candidates:
                print(f"  [{l.get('id')}] {l.get('name')} — {l.get('company')} — "
                      f"milestone: {l.get('ugc_milestone_type')}")
        return {"processed": 0, "skipped": 0, "errors": 0}

    # ── Validate lead ────────────────────────────────────────────────────────
    if not lead_id:
        _log.error("Specify --lead-id or --list")
        return {"processed": 0, "skipped": 0, "errors": 1}

    leads = [l for l in get_all_leads() if str(l.get("id")) == str(lead_id)]
    if not leads:
        _log.error(f"Lead {lead_id} not found")
        return {"processed": 0, "skipped": 0, "errors": 1}

    lead = leads[0]
    lid     = str(lead.get("id"))
    company = lead.get("company", "unknown")

    if lead.get("testimonial_status") != "received":
        _log.warning(f"Lead {lid} testimonial_status is '{lead.get('testimonial_status')}' — expected 'received'. Skipping.")
        skipped = 1
        return {"processed": 0, "skipped": skipped, "errors": 0}

    # ── Load formatted testimonial ───────────────────────────────────────────
    # Find the most recent testimonial file for this company
    if TESTIMONIALS.exists():
        files = sorted(TESTIMONIALS.glob(f"{company.lower().replace(' ', '-')}-*.md"), reverse=True)
        if files:
            testimonial = _load_testimonial_file(files[0])
            if not testimonial:
                testimonial = {
                    "formatted": lead.get("testimonial_text", ""),
                    "proof_line": lead.get("testimonial_text", "")[:150],
                    "milestone": lead.get("ugc_milestone_type", ""),
                    "name": lead.get("name", ""),
                    "company": company,
                }
        else:
            testimonial = {
                "formatted": lead.get("testimonial_text", ""),
                "proof_line": lead.get("testimonial_text", "")[:150],
                "milestone": lead.get("ugc_milestone_type", ""),
                "name": lead.get("name", ""),
                "company": company,
            }
    else:
        testimonial = {
            "formatted": lead.get("testimonial_text", ""),
            "proof_line": lead.get("testimonial_text", "")[:150],
            "milestone": lead.get("ugc_milestone_type", ""),
            "name": lead.get("name", ""),
            "company": company,
        }

    if dry:
        print(f"\n[DRY RUN] Would approve and repurpose testimonial for lead {lid} ({company})")
        print(f"Formatted: {testimonial.get('formatted', '')[:200]}")
        skipped = 1
        return {"processed": 0, "skipped": skipped, "errors": 0}

    # ── Generate all 10 formats ──────────────────────────────────────────────
    formats = _generate_all_formats(testimonial)

    # ── Save content pack ────────────────────────────────────────────────────
    pack_name = f"{company.lower().replace(' ', '-')}-{today_iso}.md"
    pack_path = CONTENT_PACKS / pack_name
    try:
        CONTENT_PACKS.mkdir(parents=True, exist_ok=True)
        pack_content = _format_content_pack(company, today_iso, formats, testimonial)
        pack_path.write_text(pack_content)
        _log.info(f"Saved content pack to {pack_path}")
    except Exception as e:
        _log.error(f"Failed to write content pack: {e}")
        errors = 1
        return {"processed": 0, "skipped": 0, "errors": errors}

    # ── Update lead ──────────────────────────────────────────────────────────
    try:
        update_lead(
            lid,
            testimonial_status="approved",
        )
        _log.info(f"Lead {lid}: testimonial_status=approved")
    except Exception as e:
        _log.error(f"Failed to update lead {lid}: {e}")
        errors = 1

    try:
        update_lead(
            lid,
            testimonial_status="published",
            proof_library_updated_at=today_iso,
        )
        _log.info(f"Lead {lid}: testimonial_status=published, proof_library_updated={today_iso}")
    except Exception as e:
        _log.error(f"Failed to update lead {lid} (final status): {e}")
        errors += 1

    processed = 1
    return {"processed": processed, "skipped": skipped, "errors": errors}


def main() -> None:
    parser = argparse.ArgumentParser(
        description="UGC publish — approve testimonial, generate 10 content formats, update proof library"
    )
    parser.add_argument("--lead-id", help="Lead ID to approve and repurpose")
    parser.add_argument("--list",    action="store_true",
                        help="List all received testimonials pending approval")
    parser.add_argument("--dry-run", action="store_true", help="Preview without writing")
    args = parser.parse_args()

    if args.dry_run:
        os.environ["DRY_RUN"] = "true"

    result = run(lead_id=args.lead_id, list_received=args.list)
    print(f"\nSummary: {result}")


if __name__ == "__main__":
    main()
