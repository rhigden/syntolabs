#!/usr/bin/env python3
"""
Reply Archive — Structured Intelligence from Every Inbound Reply

Ingests the exception log and generates a weekly Reply Intelligence Digest:
- Categorizes all replies by objection type
- Surfaces patterns: what's driving "no", what's driving booking intent
- Outputs: sequence rewrite recommendations, new decision tree branches needed

Run: python3 scripts/reply_archive.py
Cron: Weekly (e.g. every Monday at 9am EDT)
"""

from pathlib import Path
from datetime import timezone, datetime, timedelta
import json
import re
import csv

import sys as _sys
from pathlib import Path as _Path
if __name__ == "__main__":
    _root = _Path(__file__).resolve().parent.parent.parent
    if str(_root) not in _sys.path:
        _sys.path.insert(0, str(_root))


def _now():
    return datetime.now(timezone.utc)

# Paths
SCRIPT_DIR = Path(__file__).parent
EXCEPTION_LOG = SCRIPT_DIR.parent.parent.parent / "operations" / "sops" / "3-reply-playbook" / "reply-playbook-exception-log.md"
REPLY_HANDLER_LOG = SCRIPT_DIR.parent / "data" / "reply_handler.log"
OUTPUT_FILE = SCRIPT_DIR.parent.parent.parent / "operations" / "sops" / "3-reply-playbook" / "reply-intelligence-digest.md"


# ── Parse reply handler log for raw replies ───────────────────────────────────

def parse_reply_log() -> list[dict]:
    """Parse reply_handler.log for all inbound replies with body excerpts."""
    if not REPLY_HANDLER_LOG.exists():
        return []

    entries = []
    current_entry = {}

    for line in REPLY_HANDLER_LOG.read_text().splitlines():
        # New inbound entry
        if "[INBOUND] Processing from" in line:
            if current_entry:
                entries.append(current_entry)
            # Extract email
            m = re.search(r"Processing from ([^—]+) — '(.+)'", line)
            if m:
                current_entry = {
                    "from": m.group(1).strip(),
                    "body_preview": m.group(2).strip(),
                    "timestamp": "",
                }
        # Classification
        elif "[INBOUND] Category:" in line:
            m = re.search(r"Category: (\w+)", line)
            if m and current_entry:
                current_entry["category"] = m.group(1)
        # Reply sent
        elif "[INBOUND] Reply sent to" in line:
            if current_entry:
                current_entry["replied"] = True
        # Exception log
        elif "[EXCEPTION LOG]" in line:
            if current_entry:
                parts = line.split("|")
                if len(parts) >= 4:
                    current_entry["lead_id"] = parts[1].strip()
                    current_entry["company"] = parts[2].strip()
                    current_entry["action"] = parts[-1].strip()

        # Timestamp from log line
        ts_match = re.match(r"(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})", line)
        if ts_match and current_entry:
            current_entry["timestamp"] = ts_match.group(1)

    if current_entry:
        entries.append(current_entry)

    return entries


# ── Parse exception log table ─────────────────────────────────────────────────

def parse_exception_log() -> list[dict]:
    """Parse the exception log markdown table."""
    if not EXCEPTION_LOG.exists():
        return []

    text = EXCEPTION_LOG.read_text()
    entries = []

    # Find the Reply Log table
    in_table = False
    for line in text.splitlines():
        if "| Date | Lead ID | Company | Reply Type" in line:
            in_table = True
            continue
        if in_table:
            if line.startswith("| --"):
                continue
            if not line.startswith("|"):
                break
            parts = [p.strip() for p in line.split("|")[1:-1]]
            if len(parts) >= 5 and parts[0]:
                entries.append({
                    "date": parts[0],
                    "lead_id": parts[1],
                    "company": parts[2],
                    "reply_type": parts[3],
                    "excerpt": parts[4],
                })

    return entries


# ── Objection taxonomy ────────────────────────────────────────────────────────

OBJECTION_PATTERNS = {
    "price": ["too expensive", "price", "cost", "budget", "afford", "cheaper", "pricey", "over budget", "in the budget", "won't work for us", "pricing"],
    "timing": ["not the right time", "timing", "too busy", "right now", "later", "when we have", "after", "at the moment", "not yet", "when we"],
    "authority": ["need to talk to", "my partner", "my team", "my manager", "my boss", "we decided", "need approval", "run it by"],
    "fit": ["not a good fit", "not what we're", "don't need", "not relevant", "not looking for", "not interested", "not for us", "already have something"],
    "competitor": ["already using", "already have", "we tried", "working with", "signed with", "using another", "current vendor"],
    "size": ["too small", "too big", "not big enough", "enterprise", "not enterprise", "solo", "too many people", "our team is"],
    "scope": ["scope creep", "out of scope", "different", "not in our", "not aligned", "doesn't match"],
}

CATEGORY_LABELS = {
    "BOOKING_INTENT": "Booking Intent",
    "QUESTION": "Question",
    "NOT_INTERESTED": "Not Interested",
    "OUT_OF_OFFICE": "Out of Office",
    "REFERRAL": "Referral",
    "WRONG_PERSON": "Wrong Person",
    "AUTO_REPLY": "Auto-Reply",
    "UNCLEAR": "Unclear",
    "EMPTY": "Empty",
}


# ── Analyze patterns ──────────────────────────────────────────────────────────

def analyze_patterns(entries: list[dict]) -> dict:
    """Analyze reply patterns and generate insights."""
    total = len(entries)
    if total == 0:
        return {"total_replies": 0}

    # Count by category
    by_category: dict[str, int] = {}
    for e in entries:
        cat = e.get("category", "UNCLEAR")
        by_category[cat] = by_category.get(cat, 0) + 1

    # Objection detection from excerpts
    objection_counts: dict[str, int] = {k: 0 for k in OBJECTION_PATTERNS}
    objection_examples: dict[str, list[str]] = {k: [] for k in OBJECTION_PATTERNS}

    for e in entries:
        body = (e.get("body_preview", "") + " " + e.get("excerpt", "")).lower()
        for objection_type, patterns in OBJECTION_PATTERNS.items():
            for pattern in patterns:
                if pattern in body and len(objection_examples[objection_type]) < 3:
                    excerpt = e.get("body_preview", "") or e.get("excerpt", "")
                    if excerpt:
                        objection_examples[objection_type].append(excerpt[:80])
                    objection_counts[objection_type] += 1

    # Sequence step context
    steps = {}
    for e in entries:
        step = e.get("step", "unknown")
        steps[step] = steps.get(step, 0) + 1

    return {
        "total_replies": total,
        "by_category": by_category,
        "objection_counts": objection_counts,
        "objection_examples": objection_examples,
        "steps": steps,
    }


# ── Generate digest ───────────────────────────────────────────────────────────

def generate_digest(entries: list[dict], log_entries: list[dict], analysis: dict) -> str:
    """Generate the weekly Reply Intelligence Digest markdown."""

    date = _now().strftime("%Y-%m-%d")
    week_ago = (_now() - timedelta(days=7)).strftime("%Y-%m-%d")

    # Recent entries (last 7 days)
    recent = [e for e in log_entries if e.get("timestamp", "") >= week_ago]
    recent_log_entries = [e for e in log_entries if e.get("timestamp", "") >= week_ago]

    lines = [
        f"# Reply Intelligence Digest",
        f"**Generated:** {date}",
        f"**Period:** Last 7 days",
        f"**Total replies processed:** {analysis['total_replies']}",
        "",
        "---",
        "",
        "## Reply Volume by Category",
        "",
    ]

    # Category breakdown
    cat_lines = []
    for cat, count in sorted(analysis.get("by_category", {}).items(), key=lambda x: -x[1]):
        pct = (count / analysis["total_replies"] * 100) if analysis["total_replies"] else 0
        label = CATEGORY_LABELS.get(cat, cat)
        emoji = {
            "BOOKING_INTENT": "🟢",
            "QUESTION": "🔵",
            "NOT_INTERESTED": "🔴",
            "OUT_OF_OFFICE": "🟡",
            "REFERRAL": "🟣",
            "WRONG_PERSON": "⚪",
            "AUTO_REPLY": "⚫",
            "UNCLEAR": "⚪",
            "EMPTY": "⚪",
        }.get(cat, "⚪")
        cat_lines.append(f"- {emoji} **{label}** — {count} ({pct:.0f}%)")
    lines.extend(cat_lines or ["_No replies in this period_"])
    lines.append("")

    # Objection patterns
    lines.extend([
        "## Objection Patterns Detected",
        "",
    ])
    obj_found = False
    for obj_type, count in sorted(analysis.get("objection_counts", {}).items(), key=lambda x: -x[1]):
        if count > 0:
            obj_found = True
            examples = analysis["objection_examples"][obj_type]
            lines.append(f"### {obj_type.title()} ({count} occurrences)")
            for ex in examples[:3]:
                lines.append(f"> \"{ex}\"")
            lines.append("")
    if not obj_found:
        lines.append("_No specific objection patterns detected in this period._")
        lines.append("")

    # Sequence step analysis
    if analysis.get("steps"):
        lines.extend([
            "## Replies by Sequence Step",
            "",
        ])
        for step, count in sorted(analysis["steps"].items(), key=lambda x: str(x[0])):
            lines.append(f"- **Step {step}:** {count} replies")
        lines.append("")

    # Recent raw replies
    if recent_log_entries:
        lines.extend([
            "## Recent Replies (Last 7 Days)",
            "",
        ])
        for e in recent_log_entries[-20:]:
            cat = e.get("category", "UNCLEAR")
            label = CATEGORY_LABELS.get(cat, cat)
            lines.append(f"**[{e.get('timestamp', '?')}] {e.get('from', '?')}** — {label}")
            lines.append(f"> {e.get('body_preview', '')[:120]}")
            lines.append("")
    elif entries:
        lines.extend([
            "## All-Time Reply Log (Last 20)",
            "",
        ])
        for e in entries[-20:]:
            lines.append(f"- **{e.get('date', '?')}** | {e.get('company', '?')} | {e.get('reply_type', '?')} | {e.get('excerpt', '')[:60]}")

    # Sequence rewrite recommendations
    lines.extend([
        "---",
        "",
        "## Sequence Rewrite Recommendations",
        "",
    ])

    recommendations = []
    by_cat = analysis.get("by_category", {})
    obj_counts = analysis.get("objection_counts", {})

    if obj_counts.get("price", 0) >= 2:
        recommendations.append(
            "**Price objection (step 2):** Add a price-handling response to email 2. "
            "Key proof: 'If it doesn't save you 15+ hours in the first month, we refund — no questions asked.' "
            "This reframes cost as risk reversal."
        )
    if obj_counts.get("timing", 0) >= 2:
        recommendations.append(
            "**Timing objection:** Add a timing reframe to email 4 (permission close). "
            "Acknowledge the 'not right time' directly: 'If timing is the issue, here's when to revisit — no pressure until then.'"
        )
    if obj_counts.get("authority", 0) >= 1:
        recommendations.append(
            "**Authority/team objection:** Add a 'decision maker' handling line to email 3 or 4. "
            "Reference that many of our best clients needed to loop in a partner first."
        )
    if obj_counts.get("competitor", 0) >= 1:
        recommendations.append(
            "**Competitor mention:** When a lead mentions an existing vendor, add a comparison proof point to email 2 or 3. "
            "The guarantee handles this: 'We're not here to replace what you have — we're here to make it work better.'"
        )
    if by_cat.get("UNCLEAR", 0) + by_cat.get("AUTO_REPLY", 0) >= 3:
        recommendations.append(
            "**High UNCLEAR/AUTO_REPLY rate:** Consider tightening the entry gate or adding a warm-up sequence. "
            "These leads may not be ICP-qualified yet."
        )
    if by_cat.get("BOOKING_INTENT", 0) >= 1:
        recommendations.append(
            f"**Booking intent rate ({by_cat['BOOKING_INTENT']}):** Track time-to-booking from first reply to Calendly click. "
            "If >24hrs, consider whether the Calendly link is buried or if the confirmation reply is too slow."
        )

    if recommendations:
        for r in recommendations:
            lines.append(f"- {r}")
    else:
        lines.append("_No specific recommendations this week. Reply volume may be too low for pattern detection._")

    lines.extend([
        "",
        "---",
        "",
        f"*Reply Intelligence Digest — generated by Roberto on {date}*",
        f"*Next run: 7 days. For manual review: check #reply-archive channel every Monday.*",
    ])

    return "\n".join(lines)


# ── Main ──────────────────────────────────────────────────────────────────────

def run():
    print(f"[Reply Archive] Running — {_now().strftime('%Y-%m-%d %H:%M UTC')}")

    log_entries = parse_reply_log()
    exception_entries = parse_exception_log()
    all_entries = exception_entries + log_entries

    analysis = analyze_patterns(all_entries)
    print(f"[Reply Archive] Found {analysis['total_replies']} total replies")
    print(f"[Reply Archive] Categories: {analysis.get('by_category', {})}")

    digest = generate_digest(exception_entries, log_entries, analysis)
    OUTPUT_FILE.write_text(digest)
    print(f"[Reply Archive] Digest written to {OUTPUT_FILE}")

    # Print summary to stdout for cron logs
    by_cat = analysis.get("by_category", {})
    print(f"\nSummary:")
    for cat, count in sorted(by_cat.items(), key=lambda x: -x[1]):
        print(f"  {cat}: {count}")

    return analysis


if __name__ == "__main__":
    run()
