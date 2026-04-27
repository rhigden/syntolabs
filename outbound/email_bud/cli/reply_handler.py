#!/usr/bin/env python3
"""
reply_handler.py — Syntolabs AI Reply Handler

Detects unread replies from leads, classifies them using the reply playbook,
generates contextual AI replies, and sends them via Resend with proper threading.

Handles:
- All reply categories via AI generation (BOOKING_INTENT, QUESTION, NOT_INTERESTED, etc.)
- OOO auto-pause: extracts return date, schedules follow-up
- Reply exception log: writes every reply to the exception log
- Loss reason: properly maps NOT_INTERESTED to closed_lost pipeline

Usage:
    python3 scripts/reply_handler.py
    DRY_RUN=true python3 scripts/reply_handler.py
"""

from __future__ import annotations

import json
import logging
import os
import re
import signal
import sys
import time
from datetime import timezone, datetime, timedelta
from pathlib import Path
from typing import Any

# Ensure we use the project venv
_VENV_PY = Path(__file__).parent.parent.parent / ".venv" / "bin" / "python3"
if _VENV_PY.exists() and sys.executable != str(_VENV_PY):
    import subprocess

    result = subprocess.run([str(_VENV_PY), __file__] + sys.argv[1:])
    raise SystemExit(result.returncode)

from dotenv import load_dotenv

load_dotenv(Path(__file__).parent.parent.parent / ".env")

import requests

_root = str(Path(__file__).parent.parent.parent)
if _root not in sys.path:
    sys.path.insert(0, _root)

from email_bud.data import get_all_leads, update_lead
from email_bud.send import send_email
from email_bud.shared.base import is_dry_run
from email_bud.crm_tasks import create_task
from email_bud.shared.pii import mask_email, mask_body

# Graceful shutdown support
_shutdown_requested = False


def _handle_shutdown(signum, frame):
    """Set shutdown flag on SIGTERM/SIGINT for clean batch exit."""
    global _shutdown_requested
    _shutdown_requested = True


signal.signal(signal.SIGTERM, _handle_shutdown)
signal.signal(signal.SIGINT, _handle_shutdown)


def _now():
    return datetime.now(timezone.utc)


DRY_RUN = is_dry_run()

RESEND_API_KEY = os.getenv("RESEND_API_KEY", "")
CAL_BOOKING_URL = os.getenv(
    "CAL_BOOKING_URL", "https://cal.com/rhigden-sonam-sherpa/discovery-call"
)
ALERT_EMAIL = os.getenv("ALERT_EMAIL", "rhigden@syntolabs.xyz")

# ── File Logging ───────────────────────────────────────────────────────────────

LOG_DIR = Path(__file__).parent.parent / "data"
LOG_DIR.mkdir(parents=True, exist_ok=True)
REPLY_LOG_FILE = LOG_DIR / "reply_handler.log"
EXCEPTION_LOG_FILE = (
    Path(__file__).parent.parent.parent.parent
    / "operations"
    / "sops"
    / "3-reply-playbook"
    / "reply-playbook-exception-log.md"
)

_file_handler = logging.FileHandler(REPLY_LOG_FILE, encoding="utf-8")
_file_handler.setLevel(logging.INFO)
_file_handler.setFormatter(
    logging.Formatter("%(asctime)s %(levelname)-8s %(message)s", datefmt="%Y-%m-%d %H:%M:%S")
)

_console_handler = logging.StreamHandler()
_console_handler.setLevel(logging.INFO)
_console_handler.setFormatter(
    logging.Formatter("%(asctime)s %(levelname)-8s %(message)s", datefmt="%Y-%m-%d %H:%M:%S")
)

log = logging.getLogger(__name__)
log.addHandler(_console_handler)
log.addHandler(_file_handler)
log.setLevel(logging.INFO)


# ── Config ────────────────────────────────────────────────────────────────────

_session = requests.Session()
_session.headers.update({"Authorization": f"Bearer {RESEND_API_KEY}"} if RESEND_API_KEY else {})


# ── Reply Classification ───────────────────────────────────────────────────────


def classify_reply(subject: str, body: str) -> str:
    """Classify a reply using the Reply Playbook decision tree.

    Returns: BOOKING_INTENT | QUESTION | NOT_INTERESTED |
             OUT_OF_OFFICE | REFERRAL | WRONG_PERSON | AUTO_REPLY | UNCLEAR

    Priority order: NOT_INTERESTED > OUT_OF_OFFICE > WRONG_PERSON > REFERRAL >
                    BOOKING_INTENT (with negation guard) > QUESTION > AUTO_REPLY
    """
    combined = (subject + " " + body).lower()
    body_lower = body.lower()

    # NOT_INTERESTED — check FIRST, highest-priority signal
    neg = [
        r"not interested",
        r"stop emailing",
        r"\bremove\b.*\bemail\b",
        r"don't want",
        r"no thanks",
        r"leave me alone",
        r"take me off",
        r"unsubscribe",
        r"do not contact",
        r"not looking for",
        r"not a good fit",
        r"please don't",
        r"do not reach out",
    ]
    if any(re.search(p, body_lower) for p in neg):
        return "NOT_INTERESTED"

    # OUT_OF_OFFICE — check AFTER NOT_INTERESTED ("I'm OOO and not interested" → NOT_INTERESTED)
    if re.search(
        r"\b(out of office|away until|back on|returning|will be out|oof|not (in|available)|in the office|currently out)\b",
        combined,
    ):
        if not any(re.search(p, body_lower) for p in neg):
            return "OUT_OF_OFFICE"

    # WRONG_PERSON — check before BOOKING_INTENT (prevents "talk to someone else" matching booking)
    wrong = [
        r"\b(I left|no longer at|not with|not the right|i'm not |i am not |I no longer|no longer with)\b"
    ]
    if any(re.search(p, body_lower) for p in wrong):
        return "WRONG_PERSON"

    # REFERRAL — check before BOOKING_INTENT
    ref = [
        r"\b(colleague|fellow|partner|instead of me|talk to .*instead|point you to|you should talk to|reaching out to|forwarded your|shared this with)\b"
    ]
    if any(re.search(p, body_lower) for p in ref):
        return "REFERRAL"

    # BOOKING_INTENT — with negation guard against "remove me" matching "talk"
    book = [
        r"\b(call|talk|schedule|book|zoom|meeting|30 min|15 min|google meet|hop on|call me|let's talk|let's chat|can we meet)\b"
    ]
    if any(re.search(p, body_lower) for p in book):
        if not any(re.search(p, body_lower) for p in neg + wrong + ref):
            return "BOOKING_INTENT"

    # QUESTION
    q = [
        r"\bhow (do|does|can|could|to)|what('s| is| are)|can you|could you|explain|tell me|interested in|want to know|does it (actually|really)\b"
    ]
    if any(re.search(p, body_lower) for p in q):
        return "QUESTION"

    # AUTO_REPLY — known auto-reply / no-human patterns only
    # NOTE: "ok" and "okay" are removed — short human acknowledgments exist and deserve a reply.
    # They will fall through to UNCLEAR and get a warm check-in.
    stripped = body_lower.strip()
    auto_patterns = (
        "thanks",
        "got it",
        "👍",
        "received",
        "cheers",
        "thank you",
        "noted",
        "appreciated",
        "👍🏻",
        "👍🏼",
        "👍🏽",
        "best",
        "regards",
        "sent from my",
        "mobile",
        "out of office",
        "away from",
        "currently away",
    )
    if stripped in auto_patterns:
        return "AUTO_REPLY"

    return "UNCLEAR"


# ── Fallback Classifier (Second AI Opinion) ───────────────────────────────────

FALLBACK_PROMPT_TEMPLATE = """You are a second-opinion email classifier. A first AI classifier looked at this reply and classified it as: {first_category}.

Your job: read the reply below and decide if you agree or if you would classify it differently.

Reply:
---
{reply_body}
---

Output your response as JSON only (no markdown fences):
{{"agreed": true/false, "classification": "BOOKING_INTENT|QUESTION|NOT_INTERESTED|OUT_OF_OFFICE|REFERRAL|WRONG_PERSON|AUTO_REPLY|UNCLEAR", "confidence": "high|medium|low", "reason": "one sentence explaining your reasoning"}}
"""


def fallback_classify(first_category: str, reply_body: str, timeout: int = 20) -> dict:
    """Second AI opinion on classification. Returns dict with agreed, classification, confidence, reason.

    Logs the result for 4 weeks before implementing any hold-for-review queue.
    """
    if first_category != "UNCLEAR":
        # Only run fallback on UNCLEAR — that's where the uncertainty lives
        return {
            "agreed": True,
            "classification": first_category,
            "confidence": "high",
            "reason": "first classification not UNCLEAR, no second opinion needed",
        }

    import subprocess

    prompt = FALLBACK_PROMPT_TEMPLATE.format(
        first_category=first_category,
        reply_body=reply_body[:1500],
    )

    try:
        result = subprocess.run(
            ["openclaw", "agent", "--agent", "system", "--message", prompt, "--thinking", "off"],
            capture_output=True,
            text=True,
            timeout=timeout,
            env={**os.environ, "DRY_RUN": "false"},
        )
        output = result.stdout.strip()

        # Re-use the hardened parser — handles code fences, prose-wrapped JSON, etc.
        # parse_error sentinel means malformed output → default to UNCLEAR (safe)
        parsed = _parse_agent_json(output)
        if parsed.get("parse_error"):
            log.warning(f"[FALLBACK] Malformed output from fallback agent — raw: {output[:200]!r}")
            return {
                "agreed": True,
                "classification": "UNCLEAR",
                "confidence": "low",
                "reason": "parse error in fallback, defaulting to UNCLEAR",
            }
        return {
            "agreed": parsed.get("agreed", True),
            "classification": parsed.get("classification", "UNCLEAR"),
            "confidence": parsed.get("confidence", "medium"),
            "reason": parsed.get("reason", "")[:200],
        }

    except subprocess.TimeoutExpired:
        log.warning(
            "[FALLBACK] Timeout on fallback classifier — proceeding with first classification"
        )
        return {
            "agreed": True,
            "classification": "UNCLEAR",
            "confidence": "low",
            "reason": "timeout, defaulting to first classification",
        }
    except Exception as e:
        log.warning(
            f"[FALLBACK] Fallback classifier error: {e} — proceeding with first classification"
        )
        return {
            "agreed": True,
            "classification": "UNCLEAR",
            "confidence": "low",
            "reason": f"error: {e}, defaulting to first classification",
        }


# ── Reply Templates ────────────────────────────────────────────────────────────

# ── AI Reply Generation via OpenClaw Sub-agent ─────────────────────────────────

# Load SKILL.md (operating instructions) + sdr-prompt.md (business context).
# Prefer the workspace copy of the skill, fall back to .claude.
# SKILL.md is the primary instruction layer; sdr-prompt.md is injected as
# additional context below it so the AI knows the full business picture.
_RSDR_SKILL_DIR = Path(__file__).resolve().parents[3] / ".workspace" / "skills" / "rsdr"

_SKILL_PATH = _RSDR_SKILL_DIR / "SKILL.md"
_SDR_CONTEXT_PATH = _RSDR_SKILL_DIR / "references" / "sdr-prompt.md"

try:
    SYSTEM_PROMPT = _SKILL_PATH.read_text().strip()
    log.info(f"[STARTUP] Loaded SKILL.md from {_SKILL_PATH}")
except Exception:
    log.warning(f"[STARTUP] Could not load SKILL.md from {_SKILL_PATH}")
    SYSTEM_PROMPT = "(skill file not found)"

try:
    _ctx = _SDR_CONTEXT_PATH.read_text().strip()
    _BUSINESS_CONTEXT = f"\n\n# BUSINESS CONTEXT\n\n{_ctx}"
    log.info(f"[STARTUP] Loaded business context from {_SDR_CONTEXT_PATH}")
except Exception:
    _BUSINESS_CONTEXT = ""
    log.warning("[STARTUP] Could not load business context — sdr-prompt.md not found")

# ── Pre-flight Evals (rsdr skill health check) ────────────────────────────────
# Runs a quick 5-eval smoke test on startup if RSDR_PREFLIGHT=true.
# Fails open (logs warning but doesn't block) so production isn't disrupted.

_RSDR_PREFLIGHT_EVALS = _RSDR_SKILL_DIR / "evals" / "evals.json"
_RSDR_PREFLIGHT_RUNNER = _RSDR_SKILL_DIR / "evals" / "run_evals.py"


def _rsdr_preflight_check() -> bool:
    """Run a quick 5-eval smoke test of the rsdr skill. Returns True if all pass."""
    if os.getenv("RSDR_PREFLIGHT", "").lower() not in ("true", "1", "yes"):
        return True  # not enabled

    if not _RSDR_PREFLIGHT_EVALS.exists():
        log.warning("[PREFLIGHT] rsdr evals.json not found — skipping preflight")
        return True

    log.info("[PREFLIGHT] Running rsdr skill smoke test (5 evals)...")
    try:
        # Run a subset: the first 5 reply evals (fast, no chain dependencies)
        import tempfile

        subset_file = tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False)
        import json as _json

        all_evals = _json.loads(_RSDR_PREFLIGHT_EVALS.read_text())["evals"]
        # Pick 5 diverse evals: booking, not-interested, competitor, ooo, unclear
        smoke_ids = {
            "reply-booking",
            "reply-not-interested",
            "reply-competitor",
            "reply-ooo",
            "reply-unclear",
        }
        smoke_evals = [e for e in all_evals if e["id"] in smoke_ids]
        if len(smoke_evals) < 3:
            log.warning(f"[PREFLIGHT] Only {len(smoke_evals)} smoke evals found — skipping")
            return True

        _json.dump({"evals": smoke_evals}, subset_file)
        subset_file.close()

        # Temporarily swap the evals file, run, then restore
        import shutil

        backup = _RSDR_PREFLIGHT_EVALS.with_suffix(".json.preflight.bak")
        shutil.copy2(_RSDR_PREFLIGHT_EVALS, backup)
        shutil.copy2(subset_file.name, _RSDR_PREFLIGHT_EVALS)

        result = subprocess.run(
            [sys.executable, str(_RSDR_PREFLIGHT_RUNNER)],
            capture_output=True,
            text=True,
            timeout=120,
        )

        # Restore original evals
        shutil.move(backup, _RSDR_PREFLIGHT_EVALS)
        os.unlink(subset_file.name)

        if result.returncode != 0:
            log.warning(f"[PREFLIGHT] rsdr smoke test failed: {result.stderr[:300]}")
            return False

        # Parse results
        results_file = _RSDR_SKILL_DIR / "evals" / "results.json"
        if results_file.exists():
            results = _json.loads(results_file.read_text())
            passed = results.get("passed", 0)
            total = results.get("total", 0)
            if passed == total:
                log.info(f"[PREFLIGHT] rsdr smoke test passed: {passed}/{total}")
                return True
            else:
                log.warning(f"[PREFLIGHT] rsdr smoke test: {passed}/{total} passed")
                return False

        log.warning("[PREFLIGHT] rsdr smoke test completed but no results.json")
        return True

    except subprocess.TimeoutExpired:
        log.warning("[PREFLIGHT] rsdr smoke test timed out")
        return False
    except Exception as e:
        log.warning(f"[PREFLIGHT] rsdr smoke test error: {e}")
        return True  # fail open


USER_PROMPT_TEMPLATE = """You are Roberto, Rhigden's AI SDR at Syntolabs. Generate a reply email for a lead based on the category and context below.

LEAD CONTEXT:
- Name: {first_name}
- Company: {company}
- Sequence step: {step} (1=cold first email, 3=mid-sequence with Calendly CTA, 5=last email)
- Original subject of their reply email: {original_subject}
- Classification: {category}

LEAD'S REPLY:
---
{reply_body}
---

Follow the system prompt rules. Output valid JSON only."""


def _call_openclaw_agent(prompt: str, timeout: int = 45) -> str | None:
    """Call OpenClaw system agent via CLI and return the reply text.

    Falls back to template immediately if stdin is broken (cron/agentTurn environments
    corrupt the TTY stdin which causes subprocess.run() to hang indefinitely).
    """
    import subprocess, select as _select

    # Quick sanity check — if stdin is not a TTY or is non-blocking/empty,
    # the environment is hostile to subprocess.run() and we should skip.
    try:
        if hasattr(os, "environ"):
            # Check if we're in a cron/isolated session context
            # by testing whether subprocess.run() with stdin capture can complete.
            # If it hangs within 2s, stdin is broken → use template.
            env = os.environ.copy()
            env.pop("DRY_RUN", None)
            test = subprocess.run(
                ["echo", "stdin_ok"],
                capture_output=True,
                text=True,
                timeout=3,
                env=env,
            )
            if "stdin_ok" not in test.stdout:
                return None  # stdin broken, fall back to template
    except (subprocess.TimeoutExpired, OSError):
        log.warning("[AI REPLY] Stdin check failed — falling back to template")
        return None

    try:
        result = subprocess.run(
            [
                "/opt/homebrew/bin/openclaw",
                "agent",
                "--agent",
                "outbound",
                "--message",
                prompt,
                "--thinking",
                "off",
            ],
            capture_output=True,
            text=True,
            timeout=timeout,
            env=env,
        )
        if result.returncode == 0 and result.stdout.strip():
            return result.stdout.strip()
        elif result.returncode != 0 and result.stderr:
            log.warning(f"[AI REPLY] OpenClaw agent stderr: {result.stderr.strip()[:200]}")
    except subprocess.TimeoutExpired:
        log.warning(f"OpenClaw agent timed out after {timeout}s — falling back to template")
    except Exception as e:
        log.warning(f"OpenClaw agent error: {e} — falling back to template")

    return None


def _parse_agent_json(output: str) -> dict:
    """Parse JSON from agent output, stripping any non-JSON wrapper text.

    Handles:
    - Markdown code fences: ```json {...} ```
    - Leading/trailing prose before/after the JSON object
    - Nested JSON objects (takes the outermost { ... } span)

    Returns:
    - Parsed dict on success
    - {"skip": true} if agent explicitly returned {skip: true}
    - {"parse_error": true, "raw": first_200_chars} on failure — callers
      must check for this key and fall back to template rather than
      treating it as an empty-body response
    """
    original = output
    output = output.strip()

    # Strip markdown code fences if present: ```json ... ``` or ``` ... ```
    if output.startswith("```"):
        lines = output.splitlines()
        # Drop first line (``` or ```json) and last line (```)
        inner_lines = []
        skip_first = True
        for line in lines:
            if skip_first:
                skip_first = False
                continue
            if line.strip() == "```":
                break
            inner_lines.append(line)
        output = "\n".join(inner_lines).strip()

    # Find outermost JSON object
    start = output.find("{")
    end = output.rfind("}") + 1
    if start != -1 and end > start:
        json_str = output[start:end]
        try:
            return json.loads(json_str)
        except json.JSONDecodeError as exc:
            log.warning(f"[AI REPLY] JSON parse error: {exc} | raw (first 300): {original[:300]!r}")
            return {"parse_error": True, "raw": original[:200]}

    # No JSON object found at all
    log.warning(
        f"[AI REPLY] No JSON object found in agent output | raw (first 300): {original[:300]!r}"
    )
    return {"parse_error": True, "raw": original[:200]}


def generate_ai_reply(
    category: str,
    lead: dict[str, Any],
    reply_body: str,
    original_subject: str,
) -> tuple[str, str] | tuple[None, None]:
    """Generate a contextual AI reply via OpenClaw sub-agent.

    Falls back to the template-based build_reply() on failure.
    Returns (subject, body) tuple, or (None, None) if the agent
    says to skip (e.g. AUTO_REPLY).
    """
    first_name = (lead.get("name") or "there").split()[0]
    company = lead.get("company", "their company")
    step = lead.get("email_sequence_step", "?")

    user_prompt = USER_PROMPT_TEMPLATE.format(
        first_name=first_name,
        company=company,
        step=step,
        original_subject=original_subject or "(no subject)",
        reply_body=reply_body[:2000],
        category=category,
    )

    full_prompt = f"{SYSTEM_PROMPT}{_BUSINESS_CONTEXT}\n\n---\n\n{user_prompt}"

    log.info(f"[AI REPLY] Spawning OpenClaw sub-agent for {category} reply...")
    raw_output = _call_openclaw_agent(full_prompt, timeout=45)

    if not raw_output:
        return None, None  # fall back to template

    parsed = _parse_agent_json(raw_output)

    # parse_error means the agent returned malformed/non-JSON output
    # The warning with raw content was already logged inside _parse_agent_json
    if parsed.get("parse_error"):
        log.warning("[AI REPLY] Malformed agent output — falling back to template")
        return None, None

    if parsed.get("skip"):
        log.info("[AI REPLY] Agent said skip — no reply needed")
        return None, None

    subject = parsed.get(
        "subject", f"Re: {original_subject}" if original_subject else "Following up"
    )
    body = parsed.get("body", "")

    if not body:
        log.warning(
            "[AI REPLY] Agent returned valid JSON but empty body — falling back to template"
        )
        return None, None

    log.info(f"[AI REPLY] Generated: subject='{subject[:60]}' body_len={len(body)}")
    return subject, body


def build_reply(
    category: str, lead: dict[str, Any], reply_body: str, original_subject: str = "your email"
) -> tuple[str, str]:
    """Build (subject, body) for a reply based on classification."""
    first_name = (lead.get("name") or "there").split()[0]
    company = lead.get("company", "")
    co_line = f" for {company}" if company else ""

    # Use the actual original subject from the lead's reply email, not subject_variant (A/B field)
    # Strip any existing "Re: " prefix to avoid "Re: Re: ..." — Gmail adds it, we must not duplicate
    their_subject = original_subject if original_subject not in ("", "None", None) else "your email"
    their_subject = re.sub(r"^re:\s+", "", their_subject, flags=re.IGNORECASE)
    subject = f"Re: {their_subject}"

    if category == "BOOKING_INTENT":
        return (
            subject,
            f"""{first_name},

Thanks for getting back — I can tell this is top of mind.

Here's my calendar: {CAL_BOOKING_URL}

30 minutes, no pitch. I'll look at{co_line} and tell you exactly where the gaps are — and whether the fix is worth it.

If the timing isn't right, no pressure. The offer stands whenever you're ready.

Rhigden
Syntolabs""",
        )

    if category == "QUESTION":
        lines = [l.strip() for l in reply_body.split("\n") if l.strip()]
        question_preview = " ".join(lines[:3])[:150]
        return (
            subject,
            f"""{first_name},

Thanks for writing back — good question.

To give you a useful answer: {question_preview}

Happy to walk you through what that looks like for{co_line}. Here's my calendar — 15 minutes, no prep needed from you: {CAL_BOOKING_URL}

Rhigden
Syntolabs""",
        )

    if category == "NOT_INTERESTED":
        return (
            subject,
            f"""Understood — I'll stop here.

Best of luck with everything, {first_name}.

Rhigden""",
        )

    if category == "OUT_OF_OFFICE":
        return_date = extract_ooo_return_date(reply_body)
        if return_date:
            return (
                subject,
                f"""{first_name},

Hope you have a good trip. I'll follow up when you're back — no rush.

Enjoy,
Rhigden
Syntolabs""",
            )
        return (
            subject,
            f"""{first_name},

Hope you have a good trip. I'll follow up when you're back.

Enjoy,
Rhigden
Syntolabs""",
        )

    if category == "REFERRAL":
        m = re.search(
            r"(?:talk to|contact|reach out to|could try)[:\s]+([A-Z][a-z]+ [A-Z][a-z]+|[^@\s]+@[^\s]+)",
            reply_body,
        )
        colleague_info = m.group(1) if m else "your colleague"
        return (
            subject,
            f"""{first_name},

Thanks for the heads up — I appreciate it.

I'll reach out to {colleague_info}. And if you ever want to revisit this yourself, I'm still around.

Rhigden
Syntolabs""",
        )

    if category == "WRONG_PERSON":
        return (
            subject,
            f"""{first_name},

Thanks for letting me know — do you know who handles this now?

Rhigden
Syntolabs""",
        )

    if category == "AUTO_REPLY":
        return "", ""

    return (
        subject,
        f"""{first_name},

Thanks for getting back. Still happy to chat if useful — here's my calendar: {CAL_BOOKING_URL}

No rush if the timing isn't right.

Rhigden
Syntolabs""",
    )


# ── OOO Date Extraction (Improved) ───────────────────────────────────────────


def extract_ooo_return_date(body: str) -> str | None:
    """Extract return date from an OOO reply body.

    Handles: "back on Jan 15", "returning 1/20", "back Jan 15th", "back next week", etc.
    Returns a human-readable date string or None.
    """
    patterns = [
        # "back on January 15th"
        r"back on (\w+ \d+(?:st|nd|rd|th)?)",
        # "back Jan 15th"
        r"back (\w+ \d+(?:st|nd|rd|th)?)",
        # "returning 01/20"
        r"returning (\d+/\d+)",
        # "back 01/20"
        r"back (\d+/\d+)",
        # "until Jan 15"
        r"until (\w+ \d+)",
        # "from Jan 15"
        r"from (\w+ \d+)",
        # "back next week" / "after the holidays" (no specific date)
        r"back (next week|after the holidays|next month|next year)",
        # "back tomorrow"
        r"back (tomorrow)",
        # "back Monday" / "back Friday" etc.
        r"back (monday|tuesday|wednesday|thursday|friday|saturday|sunday)",
    ]

    for pat in patterns:
        m = re.search(pat, body, re.IGNORECASE)
        if m:
            return m.group(1).strip()
    return None


# ── BOOKING_INTENT Alert ───────────────────────────────────────────────────────


def _create_reply_task(category: str, lead: dict[str, Any], note: str) -> None:
    """Create a CRM task for a reply category."""
    type_map = {
        "BOOKING_INTENT": "BOOKING_INTENT",
        "QUESTION": "QUESTION",
        "REFERRAL": "REFERRAL",
        "NOT_INTERESTED": "NOT_INTERESTED",
    }
    task_type = type_map.get(category)
    if not task_type:
        return
    create_task(
        task_type=task_type,  # type: ignore[arg-type]
        lead_id=str(lead.get("id", "")),
        email=lead.get("email", ""),
        name=lead.get("name", ""),
        company=lead.get("company", ""),
        note=note,
        extra_fields={
            "fit_score": lead.get("fit_score", ""),
            "engagement_score": lead.get("engagement_score", ""),
            "total_score": lead.get("total_score", ""),
        },
    )


def send_booking_alert(lead: dict[str, Any], message_id: str | None = None) -> None:
    """Send an immediate alert when BOOKING_INTENT is detected.

    Also sends a Calendly confirmation reply to the lead and creates a CRM task.
    """
    first_name = (lead.get("name") or "there").split()[0]
    company = lead.get("company", "")
    email = lead.get("email", "")

    # Always log prominently first
    log.info(
        f"🚨 BOOKING INTENT: {lead.get('name')} <{mask_email(email)}> at {company} — {CAL_BOOKING_URL}"
    )

    # Create CRM task (deduplicated by lead_id + type)
    _create_reply_task(
        "BOOKING_INTENT",
        lead,
        f"Replied asking to book — Calendly link sent. Fit={lead.get('fit_score')} Eng={lead.get('engagement_score')} Total={lead.get('total_score')}",
    )

    # Build Calendly confirmation reply to send back to the lead
    reply_body = (
        f"Good timing. This week works — {CAL_BOOKING_URL} — pick a slot that fits. "
        f"Looking forward to hearing where {company} is stuck.\n\n"
        f"Rhigden / Syntolabs"
    )

    # Thread to the lead's reply using its SMTP Message-ID, falling back to our last sent message
    received_msg_id = message_id or ""
    sent_msg_id = lead.get("resend_message_id", "").strip()
    in_reply_to = received_msg_id if received_msg_id else (sent_msg_id if sent_msg_id else None)
    all_ids_raw = lead.get("all_resend_message_ids", "[]")
    try:
        all_ids: list[str] = json.loads(all_ids_raw) if all_ids_raw not in ("", "None") else []
    except (json.JSONDecodeError, TypeError):
        all_ids = []
    references: list[str] | None = all_ids + [in_reply_to] if in_reply_to else None

    lead_id = str(lead.get("id", ""))

    # Send Calendly confirmation to the lead
    try:
        msg_result = send_email(
            to=email,
            subject="Re: Your booking request",
            body=reply_body,
            idempotency_key=f"booking-confirm-{lead_id}-{int(_now().timestamp())}",
            in_reply_to=in_reply_to,
            references=references,
        )
        if msg_result.get("success"):
            msg_id = msg_result.get("message_id", "") or msg_result.get("id", "")
            all_ids.append(msg_id)
            update_lead(
                lead_id,
                last_response_at=_now().isoformat(),
                awaiting_reply_from_us="False",
                all_resend_message_ids=json.dumps(all_ids),
                resend_message_id=msg_id,
            )
            log.info(f"Booking confirmation sent to {mask_email(email)}")
        else:
            log.warning(f"Booking confirmation failed for {mask_email(email)}: {msg_result}")
    except Exception as e:
        log.error(f"Failed to send booking confirmation to {mask_email(email)}: {e}")

    # Alert Rhigden
    if ALERT_EMAIL and ALERT_EMAIL != "rhigden@syntolabs.xyz":
        body = f"""BOOKING INTENT DETECTED

Lead: {first_name} <{email}>
Company: {company}
Fit Score: {lead.get("fit_score", "?")}
Engagement Score: {lead.get("engagement_score", "?")}
Total Score: {lead.get("total_score", "?")}

Calendly link: {CAL_BOOKING_URL}

Calendly confirmation has been sent to the lead automatically.
2-hour SLA: follow up personally if they don't book.
"""
        try:
            send_email(
                to=ALERT_EMAIL,
                subject=f"🚨 BOOKING INTENT: {first_name} at {company}",
                body=body,
                idempotency_key=f"booking-alert-{lead_id}-{int(_now().timestamp())}",
            )
            log.info(f"Booking alert sent to {ALERT_EMAIL}")
        except Exception as e:
            log.error(f"Failed to send booking alert: {e}")


# ── Reply Body Fetcher ─────────────────────────────────────────────────────────


def fetch_reply_body(email_id: str, lead: dict[str, Any] | None = None) -> str:
    """Fetch email body from Resend API or from lead record."""
    body_from_lead = ""
    if lead:
        # Check if we have the body stored directly in the lead record
        if lead.get("last_reply_body", "").strip():
            body_from_lead = lead["last_reply_body"].strip()
        # Fallback: subject_variant used as temp store for end-to-end testing
        # Only use it if it doesn't look like an email subject line
        elif lead.get("subject_variant", "").strip():
            sv = lead["subject_variant"].strip()
            if not any(k in sv.lower() for k in ["re:", "follow", "proposal", "audit", "48"]):
                body_from_lead = sv

    if body_from_lead:
        return body_from_lead

    if not email_id or email_id.strip() in ("", "None"):
        return ""
    if not RESEND_API_KEY:
        return ""

    try:
        # Use /emails/receiving/{id} for inbound emails, not /emails/{id} (which is for sent emails)
        resp = _session.get(
            f"https://api.resend.com/emails/receiving/{email_id.strip()}", timeout=15
        )
        if resp.status_code == 200:
            data = resp.json()
            body = data.get("body", "") or ""
            if not body and data.get("html"):
                body = re.sub(r"<[^>]+>", "", data.get("html", "") or "")
            return body
        return ""
    except Exception as e:
        log.warning(f"Error fetching email {email_id}: {e}")
        return ""


# ── Exception Log ───────────────────────────────────────────────────────────────


def _log_fallback_disagreement(
    lead: dict[str, Any], first_category: str, fb_result: dict, reply_body: str
) -> None:
    """Log fallback classifier disagreements to a JSON file for 4-week review."""
    from pathlib import Path

    log_dir = (
        Path(__file__).parent.parent.parent.parent / "operations" / "sops" / "3-reply-playbook"
    )
    disagree_file = log_dir / "fallback_disagreements.jsonl"

    entry = {
        "timestamp": _now().isoformat(),
        "lead_id": str(lead.get("id", "")),
        "email": lead.get("email", ""),
        "company": lead.get("company", ""),
        "first_classification": first_category,
        "fallback_classification": fb_result.get("classification", "?"),
        "confidence": fb_result.get("confidence", "?"),
        "reason": fb_result.get("reason", "")[:300],
        "reply_body_preview": reply_body[:200],
        "reviewed": False,
    }

    try:
        existing = []
        if disagree_file.exists():
            try:
                existing = json.loads(disagree_file.read_text())
            except Exception:
                existing = []
        existing.append(entry)
        disagree_file.write_text(json.dumps(existing, indent=2))
    except Exception as e:
        log.warning(f"[FALLBACK] Could not write disagreement log: {e}")


def append_exception_log(lead: dict[str, Any], category: str, reply_body: str, action: str) -> None:
    """Append a reply entry to the reply-playbook exception log."""
    date = _now().strftime("%Y-%m-%d %H:%M")
    lead_id = lead.get("id", "?")
    company = lead.get("company", "")
    first_name = (lead.get("name") or "?").split()[0]
    excerpt = reply_body[:120].replace("\n", " ").strip()
    log.info(
        f"[EXCEPTION LOG] {date} | {lead_id} | {first_name} | {company} | {category} | {action} | {excerpt}"
    )


# ── OOO Follow-up Scheduler ────────────────────────────────────────────────────


def schedule_ooo_followup(lead: dict[str, Any], return_date_str: str | None) -> None:
    """Write OOO follow-up to the queue file."""
    ooo_file = LOG_DIR / "ooo_followups.json"
    existing = []
    if ooo_file.exists():
        try:
            existing = json.loads(ooo_file.read_text())
        except Exception:
            existing = []

    entry = {
        "lead_id": str(lead.get("id")),
        "email": lead.get("email", ""),
        "name": lead.get("name", ""),
        "return_date": return_date_str or "unknown",
        "scheduled_at": _now().isoformat(),
    }
    existing = [e for e in existing if e.get("lead_id") != entry["lead_id"]]
    existing.append(entry)
    ooo_file.write_text(json.dumps(existing, indent=2))
    log.info(f"[OOO] Follow-up scheduled for lead {lead.get('id')} on {return_date_str}")


# ── Inbound Email Polling (Resend Receiving API) ───────────────────────────────

_INBOUND_STATE_FILE = Path(__file__).parent.parent / "data" / "inbound_processed.json"


def _get_processed_inbound_ids() -> dict[str, float]:
    """Load processed inbound email IDs with timestamps (for TTL pruning)."""
    if not _INBOUND_STATE_FILE.exists():
        return {}
    try:
        data = json.loads(_INBOUND_STATE_FILE.read_text())
        if isinstance(data, list):
            # Migrate from old list format to dict with timestamps
            return {id_: time.time() for id_ in data}
        return data
    except (json.JSONDecodeError, OSError):
        return {}


def _mark_inbound_processed(email_id: str) -> None:
    """Mark an inbound email as processed, with 30-day TTL pruning."""
    processed = _get_processed_inbound_ids()
    processed[email_id] = time.time()
    # Prune entries older than 30 days
    cutoff = time.time() - (30 * 24 * 3600)
    processed = {k: v for k, v in processed.items() if v > cutoff}
    _INBOUND_STATE_FILE.write_text(json.dumps(processed))


def _extract_reply_body(html_body: str) -> str:
    """Strip HTML, then extract only the NEW reply text (before quoted original email)."""
    # Strip HTML tags
    text = re.sub(r"<[^>]+>", "", html_body).strip()
    # Split on common quote separators to get only the new reply text
    for sep in ["On Mon,", "On Tue,", "On Wed,", "On Thu,", "On Fri,", "On Sat,", "On Sun,", "---"]:
        if sep in text:
            text = text.split(sep)[0].strip()
    return text


def _poll_inbound_emails() -> list[dict[str, Any]]:
    """Poll Resend Receiving API for new inbound emails.

    Checks /emails/receiving, filters out already-processed and non-lead emails,
    extracts reply text, and returns a list of processed inbound events.

    Returns:
        List of dicts: {email_id, from_email, to_email, subject, body, lead, received_at}
    """
    if not RESEND_API_KEY:
        log.warning("[INBOUND POLL] RESEND_API_KEY not set — skipping inbound poll")
        return []

    processed_ids = _get_processed_inbound_ids()
    results: list[dict[str, Any]] = []
    all_emails: list[dict[str, Any]] = []
    cursor: str | None = None
    page_count = 0

    while True:
        page_count += 1
        url = "https://api.resend.com/emails/receiving"
        params = {}
        if cursor:
            params["starting_after"] = cursor

        try:
            resp = _session.get(
                url,
                headers={"Authorization": f"Bearer {RESEND_API_KEY}"},
                params=params,
                timeout=15,
            )
            if resp.status_code != 200:
                log.warning(f"[INBOUND POLL] API error: HTTP {resp.status_code}")
                break
        except Exception as e:
            log.warning(f"[INBOUND POLL] Request failed: {e}")
            break

        data = resp.json()
        emails_page = data.get("data", [])
        has_more = data.get("has_more", False)
        cursor = data.get("next_cursor")

        log.info(
            f"[INBOUND POLL] Page {page_count}: {len(emails_page)} emails, has_more={has_more}"
        )
        all_emails.extend(emails_page)

        if not has_more or not cursor:
            break

    for email in all_emails:
        email_id = email.get("id", "")
        if not email_id or email_id in processed_ids:
            continue

        from_raw = email.get("from", "")
        to_addrs = email.get("to", [])
        subject = email.get("subject", "")
        created_at = email.get("created_at", "")
        message_id = email.get("message_id", "") or ""

        # Normalize from address
        from_email = from_raw.lower()
        if "<" in from_email:
            from_email = from_email.split("<")[-1].strip(">")

        # Skip non-lead inbound (DMARC reports, newsletters, etc.)
        if not from_email or not any("@" in a for a in [from_email]):
            _mark_inbound_processed(email_id)
            continue

        # Check if sender is a lead in our system
        from email_bud.data import get_lead_by_email

        lead = get_lead_by_email(from_email)
        if not lead:
            # Not a lead we track — mark processed and skip
            _mark_inbound_processed(email_id)
            continue

        # Fetch full email body
        try:
            detail_resp = _session.get(
                f"https://api.resend.com/emails/receiving/{email_id}",
                headers={"Authorization": f"Bearer {RESEND_API_KEY}"},
                timeout=10,
            )
            if detail_resp.status_code == 200:
                email_data = detail_resp.json()
                html = email_data.get("html", "")
                raw_body = _extract_reply_body(html)
            else:
                raw_body = ""
                log.warning(f"[INBOUND POLL] Could not fetch body for {email_id}")
        except Exception as e:
            raw_body = ""
            log.warning(f"[INBOUND POLL] Body fetch error: {e}")

        log.info(
            f"[INBOUND POLL] New reply from {mask_email(from_email)} — '{mask_body(raw_body)}'"
        )
        results.append(
            {
                "email_id": email_id,
                "message_id": message_id,
                "from_email": from_email,
                "to_email": to_addrs[0] if to_addrs else "",
                "subject": subject,
                "body": raw_body,
                "lead": lead,
                "received_at": created_at,
            }
        )

    return results


def _has_unprocessed_reply(lead: dict[str, Any]) -> bool:
    """True if the lead has replied and we haven't responded yet."""
    if lead.get("awaiting_reply_from_us", "").strip().lower() == "true":
        return True

    if lead.get("status", "").strip().lower() != "replied":
        return False

    last_reply_str = lead.get("last_reply_at", "").strip()
    last_response_str = lead.get("last_response_at", "").strip()

    if not last_reply_str or last_reply_str in ("", "None"):
        return False

    try:
        last_reply = datetime.fromisoformat(last_reply_str.replace("Z", "+00:00"))
        last_reply = last_reply.replace(tzinfo=None)
    except (ValueError, TypeError):
        return False

    if not last_response_str or last_response_str in ("", "None"):
        return True

    try:
        last_response = datetime.fromisoformat(last_response_str.replace("Z", "+00:00"))
        last_response = last_response.replace(tzinfo=None)
    except (ValueError, TypeError):
        return True

    return last_reply > last_response


# ── Main ──────────────────────────────────────────────────────────────────────

MAX_LOG_SIZE_MB = 5


def _rotate_log_if_needed() -> None:
    """Rotate reply_handler.log if it exceeds MAX_LOG_SIZE_MB."""
    if not REPLY_LOG_FILE.exists():
        return
    size_mb = REPLY_LOG_FILE.stat().st_size / (1024 * 1024)
    if size_mb < MAX_LOG_SIZE_MB:
        return
    # Rotate: move .log → .log.1, delete .log.1 if exists
    backup = REPLY_LOG_FILE.with_suffix(".log.1")
    if backup.exists():
        backup.unlink()
    REPLY_LOG_FILE.rename(backup)
    log.info(f"[LOG ROTATION] Rotated {REPLY_LOG_FILE} → {backup} ({size_mb:.1f}MB)")


def run() -> dict[str, int]:
    results = {"processed": 0, "sent": 0, "skipped": 0, "errors": 0}

    # Rotate log if too large
    _rotate_log_if_needed()

    all_leads = get_all_leads()

    # ── Poll Resend Receiving API for inbound replies ─────────────────────────
    inbound_events = _poll_inbound_emails()
    for event in inbound_events:
        lead = event["lead"]
        email_id = event["email_id"]
        message_id = event.get("message_id", "") or ""
        reply_body = event["body"]
        from_email = event["from_email"]
        subject = event["subject"]

        lead_id_str = str(lead["id"])
        log.info(f"[INBOUND] Processing from {mask_email(from_email)} — '{mask_body(reply_body)}'")
        _mark_inbound_processed(email_id)

        if DRY_RUN:
            cat = classify_reply(subject, reply_body) if reply_body else "EMPTY"
            log.info(f"[DRY RUN] Would reply to {mask_email(from_email)} (category: {cat})")
            results["processed"] += 1
            results["skipped"] += 1
            continue

        category = classify_reply(subject, reply_body) if reply_body else "EMPTY"

        if category in ("BOOKING_INTENT", "QUESTION", "REFERRAL"):
            _create_reply_task(category, lead, f"Reply: {reply_body[:120].strip()}")

        if category in ("AUTO_REPLY", "EMPTY"):
            append_exception_log(lead, category, reply_body, "no_reply_needed")
            results["processed"] += 1
            results["skipped"] += 1
            continue

        if category == "OUT_OF_OFFICE":
            return_date = extract_ooo_return_date(reply_body)
            schedule_ooo_followup(lead, return_date)
            append_exception_log(
                lead, category, reply_body, f"ooo_scheduled:{return_date or 'unknown'}"
            )
            results["processed"] += 1
            results["skipped"] += 1
            continue

        # Build reply — try AI, fall back to template
        # FALLBACK AGENT: run second opinion on UNCLEAR before generating reply
        if category == "UNCLEAR":
            fb = fallback_classify(category, reply_body)
            if not fb.get("agreed", True):
                log.info(
                    f"[FALLBACK DISAGREEMENT] Lead {lead_id_str} | "
                    f"First: UNCLEAR → Fallback: {fb.get('classification', '?')} "
                    f"({fb.get('confidence', '?')}) | {fb.get('reason', '?')[:80]}"
                )
                # Log to disagreement tracker for 4-week review
                _log_fallback_disagreement(lead, category, fb, reply_body)
            else:
                log.info(
                    f"[FALLBACK] Lead {lead_id_str} — agreed on UNCLEAR, confidence: {fb.get('confidence', '?')}"
                )

        ai_subject, ai_body = generate_ai_reply(category, lead, reply_body, subject)
        if ai_subject is None and ai_body is None:
            ai_subject, ai_body = build_reply(category, lead, reply_body, original_subject=subject)
        if not ai_subject or not ai_body:
            log.warning(f"[INBOUND] Could not generate reply for {mask_email(from_email)}")
            results["errors"] += 1
            continue

        # Thread using the SMTP Message-ID from the received email header (message_id),
        # NOT the Resend internal email_id. Fall back to our last sent message ID.
        received_msg_id = message_id if message_id else ""
        sent_msg_id = lead.get("resend_message_id", "").strip()
        # Thread: In-Reply-To = their Message-ID (from received email)
        # References = our Message-ID + their Message-ID (proper Gmail threading)
        in_reply_to = received_msg_id if received_msg_id else (sent_msg_id if sent_msg_id else None)
        all_ids_raw = lead.get("all_resend_message_ids", "[]")
        try:
            all_ids: list[str] = json.loads(all_ids_raw) if all_ids_raw not in ("", "None") else []
        except (json.JSONDecodeError, TypeError):
            all_ids = []
        # Build References: our previous Message-IDs + their Message-ID
        refs_for_threading = all_ids + ([in_reply_to] if in_reply_to else [])
        references = refs_for_threading if refs_for_threading else None

        from email_bud.send import send_email as _send_email
        import time as _time

        idempotency_key = f"inbound-{lead_id_str}-{email_id}"

        try:
            msg_result = _send_email(
                to=from_email,
                subject=ai_subject,
                body=ai_body,
                idempotency_key=idempotency_key,
                in_reply_to=in_reply_to,
                references=references,
            )
            if msg_result.get("success"):
                # Store our custom Message-ID (returned from send_email), not Resend's internal ID
                our_msg_id = msg_result.get("message_id", "") or msg_result.get("id", "")
                all_ids.append(our_msg_id)
                update_fields = {
                    "last_response_at": _now().isoformat(),
                    "last_reply_email_id": email_id,
                    "last_reply_message_id": message_id,
                    "awaiting_reply_from_us": "False",
                    "all_resend_message_ids": json.dumps(all_ids),
                    "resend_message_id": our_msg_id,
                }

                # NOT_INTERESTED — close properly with loss reason
                if category == "NOT_INTERESTED":
                    update_fields.update(
                        {
                            "pipeline_stage": "closed_lost",
                            "loss_reason": "not_interested",
                            "closed_lost_at": _now().isoformat(),
                        }
                    )
                    append_exception_log(lead, category, reply_body, "closed_lost:not_interested")
                    _create_reply_task(
                        "NOT_INTERESTED",
                        lead,
                        f"Closed lost: not_interested. Reply: {reply_body[:80].strip()}",
                    )
                else:
                    append_exception_log(lead, category, reply_body, "replied")

                update_lead(lead_id_str, **update_fields)
                log.info(f"[INBOUND] Reply sent to {mask_email(from_email)}")
                results["sent"] += 1
            else:
                results["errors"] += 1
        except Exception as e:
            log.error(f"[INBOUND] Send error for {mask_email(from_email)}: {e}")
            results["errors"] += 1

        results["processed"] += 1

    # ── Standard lead-based reply polling ────────────────────────────────────
    for lead in all_leads:
        if not _has_unprocessed_reply(lead):
            continue

        lead_id_str = str(lead["id"])
        email = lead.get("email", "").strip()
        log.info(f"[{lead_id_str}] Processing reply from {mask_email(email)}")

        last_reply_email_id = lead.get("last_reply_email_id", "").strip()
        reply_body = fetch_reply_body(last_reply_email_id, lead) if last_reply_email_id else ""

        if DRY_RUN:
            if reply_body:
                cat = classify_reply(lead.get("subject_variant", ""), reply_body)
            else:
                cat = "UNKNOWN (no body)"
            log.info(f"[DRY RUN] Would process reply from {mask_email(email)} (category: {cat})")
            results["processed"] += 1
            results["skipped"] += 1
            # Mark as processed even in DRY_RUN so it doesn't re-trigger on next run
            update_lead(
                lead_id_str, last_response_at=_now().isoformat(), awaiting_reply_from_us="False"
            )
            continue

        if not reply_body:
            log.warning(
                f"[{lead_id_str}] No reply body for {mask_email(email)} — marking processed anyway"
            )
            update_lead(
                lead_id_str, last_response_at=_now().isoformat(), awaiting_reply_from_us="False"
            )
            results["processed"] += 1
            results["skipped"] += 1
            continue

        category = classify_reply(lead.get("subject_variant", ""), reply_body)
        log.info(f"[{lead_id_str}] Category: {category}")

        append_exception_log(lead, category, reply_body, "pending")

        # BOOKING_INTENT / QUESTION / REFERRAL — create task for Rhigden, then AI replies
        if category in ("BOOKING_INTENT", "QUESTION", "REFERRAL"):
            note = f"Reply excerpt: {reply_body[:120].strip()}"
            _create_reply_task(category, lead, note)

        # AUTO_REPLY — no reply needed
        if category == "AUTO_REPLY":
            update_lead(
                lead_id_str, last_response_at=_now().isoformat(), awaiting_reply_from_us="False"
            )
            append_exception_log(lead, category, reply_body, "no_reply_needed")
            results["processed"] += 1
            results["skipped"] += 1
            continue

        # OUT_OF_OFFICE — schedule follow-up
        if category == "OUT_OF_OFFICE":
            return_date = extract_ooo_return_date(reply_body)
            schedule_ooo_followup(lead, return_date)
            update_lead(
                lead_id_str,
                last_response_at=_now().isoformat(),
                awaiting_reply_from_us="False",
            )
            append_exception_log(
                lead, category, reply_body, f"ooo_scheduled:{return_date or 'unknown'}"
            )
            results["processed"] += 1
            results["skipped"] += 1
            continue

        # Build the reply — try AI first, fall back to template
        original_subject = lead.get("subject_variant", "") or ""
        subject, body = generate_ai_reply(category, lead, reply_body, original_subject)
        if subject is None and body is None:
            # AI generation failed or said skip — fall back to template
            subject, body = build_reply(
                category, lead, reply_body, original_subject=original_subject
            )
        if not subject or not body:
            update_lead(
                lead_id_str, last_response_at=_now().isoformat(), awaiting_reply_from_us="False"
            )
            append_exception_log(lead, category, reply_body, "empty_body_skipped")
            results["processed"] += 1
            results["skipped"] += 1
            continue

        # Threading — use last_reply_message_id (from the received email's webhook)
        # as In-Reply-To for correct Gmail/Outlook threading.
        # Fall back to resend_message_id (our sent message) only if not available.
        received_msg_id = lead.get("last_reply_message_id", "").strip()
        sent_msg_id = lead.get("resend_message_id", "").strip()

        all_msg_ids_raw = lead.get("all_resend_message_ids", "")
        try:
            all_msg_ids: list[str] = json.loads(all_msg_ids_raw) if all_msg_ids_raw else []
        except (ValueError, TypeError):
            all_msg_ids = []

        # Prefer the received message_id for threading, fall back to our sent ID
        in_reply_to = received_msg_id if received_msg_id else (sent_msg_id if sent_msg_id else None)
        # References = our previous Message-IDs + their Message-ID (for proper Gmail threading)
        refs_chain = all_msg_ids + ([in_reply_to] if in_reply_to else [])
        references = refs_chain if refs_chain else None
        idempotency_key = f"reply-{lead_id_str}-{int(_now().timestamp())}"

        try:
            result = send_email(
                to=email,
                subject=subject,
                body=body,
                idempotency_key=idempotency_key,
                in_reply_to=in_reply_to,
                references=references,
            )
        except Exception as e:
            log.error(f"[{lead_id_str}] Failed to send reply to {mask_email(email)}: {e}")
            results["errors"] += 1
            continue

        # Store our custom Message-ID (from send_email result), not Resend's internal ID
        sent_msg_id: str = result.get("message_id", "") or result.get("id", "")
        new_all_ids = all_msg_ids + ([sent_msg_id] if sent_msg_id else [])

        # Build update fields
        update_fields = {
            "last_response_at": _now().isoformat(),
            "awaiting_reply_from_us": "False",
            "resend_message_id": sent_msg_id,
            "all_resend_message_ids": json.dumps(new_all_ids),
        }

        # NOT_INTERESTED — close properly with loss reason
        if category == "NOT_INTERESTED":
            update_fields.update(
                {
                    "pipeline_stage": "closed_lost",
                    "loss_reason": "not_interested",
                    "closed_lost_at": _now().isoformat(),
                }
            )
            append_exception_log(lead, category, reply_body, "closed_lost:not_interested")
            _create_reply_task(
                "NOT_INTERESTED",
                lead,
                f"Closed lost: not_interested. Reply: {reply_body[:80].strip()}",
            )
        else:
            append_exception_log(lead, category, reply_body, "replied")

        update_lead(lead_id_str, **update_fields)
        log.info(f"[{lead_id_str}] Replied to {mask_email(email)} ({category})")
        results["sent"] += 1
        results["processed"] += 1

        time.sleep(2)

    return results


def main() -> None:
    log.info(f"{'=' * 60}")
    log.info(f"Syntolabs Reply Handler — {_now().isoformat()}")
    log.info(f"DRY_RUN={DRY_RUN}")
    log.info(f"Reply log: {REPLY_LOG_FILE}")
    log.info(f"{'=' * 60}")

    if DRY_RUN:
        log.info("DRY RUN — no replies will be sent")

    results = run()

    log.info(f"{'=' * 60}")
    log.info(
        f"Done — processed={results['processed']}  sent={results['sent']}  "
        f"skipped={results['skipped']}  errors={results['errors']}"
    )
    log.info(f"{'=' * 60}")


if __name__ == "__main__":
    main()
