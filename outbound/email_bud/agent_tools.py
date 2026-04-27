#!/usr/bin/env .venv/bin/python3
"""
agent_tools.py — Agent-Facing Interface for Syntolabs Email Ops

Provides a clean, structured API for AI agents to inspect and act on the
email ops system without needing to parse raw CSV/JSON/log files.

Functions:
    system_status()       — full system snapshot in one call
    lead_card(lead_id)   — everything about one lead
    sequence_state(lead_id) — sequence position + next action
    send_sequence_step(lead_id, step, body_override) — one-shot send
    safe_actions()       — what this agent can and cannot do autonomously
"""

from __future__ import annotations
import logging

import csv
from email_bud.fcntl_compat import flock, LOCK_SH, LOCK_EX, LOCK_NB, LOCK_UN
import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .data import CSV_PATH, get_all_leads, get_lead_by_id, update_lead
from .crm_tasks import get_tasks as _get_crm_tasks
from .templates import EMAIL_STEPS
from .shared.base import is_dry_run

# ── Paths ────────────────────────────────────────────────────────────────────

_DATA_DIR = Path(__file__).parent / "data"
_LEADS_CSV = _DATA_DIR / "leads.csv"
_TASKS_FILE = _DATA_DIR / "crm_tasks.json"
_REPLY_HANDLER_LOG = _DATA_DIR / "reply_handler.log"
_DAILY_SENDS = _DATA_DIR / "daily_sends.json"

# ── Helpers ──────────────────────────────────────────────────────────────────

def _load_tasks_file() -> list[dict[str, Any]]:
    """Load CRM tasks raw (no fcntl — for read-only use)."""
    if not _TASKS_FILE.exists():
        return []
    try:
        return json.loads(_TASKS_FILE.read_text())
    except (json.JSONDecodeError, OSError):
        return []


def _parse_iso_or_none(s: str | None) -> datetime | None:
    if not s:
        return None
    try:
        return datetime.fromisoformat(s)
    except (ValueError, TypeError):
        return None


def _last_reply_handler_run() -> str | None:
    """Parse the most recent Reply Handler startup timestamp from the log."""
    if not _REPLY_HANDLER_LOG.exists():
        return None
    pattern = re.compile(r"(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}).*Syntolabs Reply Handler")
    last_ts: str | None = None
    for line in _REPLY_HANDLER_LOG.read_text().splitlines():
        m = pattern.search(line)
        if m and m.group(1) > (last_ts or ""):
            last_ts = m.group(1)
    return last_ts


def _parse_reply_log_for_email(email: str) -> list[dict[str, Any]]:
    """Extract conversation entries for a given email from reply_handler.log.

    Returns list of {direction, timestamp, subject, preview, category}.
    direction: "inbound" or "outbound"
    """
    if not _REPLY_HANDLER_LOG.exists():
        return []

    email_lower = email.lower()
    entries: list[dict[str, Any]] = []
    current_entry: dict[str, Any] | None = None
    current_body_lines: list[str] = []
    pattern = re.compile(r"(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})")

    for line in _REPLY_HANDLER_LOG.read_text().splitlines():
        # New inbound entry
        inbound_m = re.search(r"\[INBOUND\] Processing from ([^—]+)— '(.+)'", line)
        if inbound_m:
            if current_entry:
                current_entry["preview"] = " ".join(current_body_lines)[:100]
                entries.append(current_entry)
            ts_match = pattern.search(line)
            current_entry = {
                "direction": "inbound",
                "timestamp": ts_match.group(1) if ts_match else "",
                "from": inbound_m.group(1).strip(),
                "subject": "",
                "preview": "",
                "category": None,
            }
            current_body_lines = [inbound_m.group(2).strip()]
            continue

        # Outbound
        outbound_m = re.search(r"\[OUTBOUND\] Sent reply to ([^,]+),", line)
        if outbound_m:
            if current_entry:
                current_entry["preview"] = " ".join(current_body_lines)[:100]
                entries.append(current_entry)
            ts_match = pattern.search(line)
            current_entry = {
                "direction": "outbound",
                "timestamp": ts_match.group(1) if ts_match else "",
                "to": outbound_m.group(1).strip(),
                "subject": "",
                "preview": "",
                "category": None,
            }
            current_body_lines = []
            continue

        # Category
        cat_m = re.search(r"\[INBOUND\] Category: (\w+)", line)
        if cat_m and current_entry:
            current_entry["category"] = cat_m.group(1)
            continue

        # Body line
        if current_entry:
            body_m = re.search(r"\[INBOUND\] Body: (.+)", line)
            if body_m:
                current_body_lines.append(body_m.group(1).strip())

    if current_entry:
        current_entry["preview"] = " ".join(current_body_lines)[:100]
        entries.append(current_entry)

    # Filter to this email
    return [
        e for e in entries
        if (email_lower in e.get("from", "").lower())
        or (email_lower in e.get("to", "").lower())
    ]


def _webhook_server_up() -> bool:
    """Check if the webhook server is reachable.

    First tries the Tailscale Funnel URL (if available), then falls back to localhost:5000.
    Verifies the full POST path to /webhook with a fake event, not just port connectivity.
    """
    import urllib.request
    import json as _json

    funnel_url = os.getenv("TAILSCALE_FUNNEL_URL", "").rstrip("/")
    targets = []
    if funnel_url:
        targets.append(funnel_url + "/webhook")
    targets.append("http://localhost:5000/webhook")

    fake_event = _json.dumps({
        "type": "health_check",
        "data": {"email": "healthcheck@internal.syntolabs", "id": "HEALTH_CHECK"},
    }).encode()

    for url in targets:
        try:
            req = urllib.request.Request(
                url,
                data=fake_event,
                headers={
                    "User-Agent": "RobertoAgent/1.0",
                    "Content-Type": "application/json",
                    # Fake Svix headers — signature verification will fail but
                    # the server will still process the request and return 200
                    # for health check purposes (or 400 for bad sig — both mean server is up)
                    "svix-id": "health-check-id",
                    "svix-timestamp": "9999999999",
                    "svix-signature": "v1,deadbeef",
                },
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=3) as resp:
                # Any response (200 or 400) means the server is reachable
                return True
        except Exception as _exc:
            logging.warning("Skipping due to error: %s", _exc)
            continue
    return False


def _today_date() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


# ── Public API ────────────────────────────────────────────────────────────────

def system_status() -> dict[str, Any]:
    """Full system snapshot for an AI agent.

    Returns:
        dict with leads, tasks, recent, and system sections.
    """
    leads = get_all_leads()

    # Lead counts
    by_stage: dict[str, int] = {}
    by_step: dict[str, int] = {}
    by_mql: dict[str, int] = {}
    for lead in leads:
        stage = lead.get("pipeline_stage", "") or "Unknown"
        step = lead.get("email_sequence_step", "0") or "0"
        mql = lead.get("mql_status", "") or "unknown"
        by_stage[stage] = by_stage.get(stage, 0) + 1
        by_step[step] = by_step.get(step, 0) + 1
        by_mql[mql] = by_mql.get(mql, 0) + 1

    # CRM tasks
    tasks = _parse_iso_or_none
    raw_tasks = _load_tasks_file()
    open_tasks = [t for t in raw_tasks if t.get("status") == "open"]
    urgent = [t for t in open_tasks if t.get("priority") == "urgent"]
    now = datetime.now(timezone.utc)
    overdue = []
    for t in open_tasks:
        due = t.get("due_at")
        if due:
            try:
                due_dt = datetime.fromisoformat(due)
                if due_dt < now:
                    overdue.append(t)
            except (ValueError, TypeError):
                pass

    # Recent sends
    last_email_sent: str | None = None
    last_reply_received: str | None = None
    emails_sent_today = 0
    emails_sent_this_run = 0
    today = _today_date()

    if _DAILY_SENDS.exists():
        try:
            daily = json.loads(_DAILY_SENDS.read_text())
            emails_sent_today = daily.get(today, {}).get("sent", 0)
            emails_sent_this_run = daily.get(today, {}).get("this_run", 0)
        except (json.JSONDecodeError, OSError):
            pass

    # Parse log for last email / reply
    last_email_ts: str | None = None
    last_reply_ts: str | None = None
    if _REPLY_HANDLER_LOG.exists():
        for line in _REPLY_HANDLER_LOG.read_text().splitlines():
            if "[OUTBOUND] Sent reply to" in line or "[OUTBOUND]" in line:
                m = re.search(r"(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})", line)
                if m and m.group(1) >= (last_email_ts or ""):
                    last_email_ts = m.group(1)
            if "[INBOUND] Processing from" in line:
                m = re.search(r"(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})", line)
                if m and m.group(1) >= (last_reply_ts or ""):
                    last_reply_ts = m.group(1)

    return {
        "leads": {
            "total": len(leads),
            "by_pipeline_stage": by_stage,
            "by_step": by_step,
            "by_mql_status": by_mql,
        },
        "tasks": {
            "open": len(open_tasks),
            "urgent": len(urgent),
            "overdue": len(overdue),
        },
        "recent": {
            "last_email_sent_at": last_email_ts,
            "last_reply_received_at": last_reply_ts,
            "emails_sent_today": emails_sent_today,
            "emails_sent_this_run": emails_sent_this_run,
        },
        "system": {
            "dry_run": is_dry_run(),
            "webhook_server_up": _webhook_server_up(),
            "last_reply_handler_run": _last_reply_handler_run(),
        },
    }


def lead_card(lead_id: str) -> dict[str, Any]:
    """Everything about one lead in a structured card.

    Args:
        lead_id: The lead's string ID (e.g. "1", "TEST001").

    Returns:
        Structured lead card with contact, pipeline, sequence, conversations, tasks, enrichment.
        Returns {"error": "..."} if lead not found.
    """
    lead = get_lead_by_id(lead_id)
    if lead is None:
        return {"error": f"Lead {lead_id} not found"}

    # CRM tasks for this lead
    all_tasks = _load_tasks_file()
    lead_tasks = [
        {
            "id": t.get("id", ""),
            "type": t.get("type", ""),
            "priority": t.get("priority", ""),
            "status": t.get("status", ""),
            "due_at": t.get("due_at"),
            "note": t.get("note", ""),
        }
        for t in all_tasks
        if str(t.get("lead_id")) == str(lead_id) and t.get("status") == "open"
    ]

    # Parse conversations from log
    email = lead.get("email", "")
    conversations_raw = _parse_reply_log_for_email(email) if email else []

    # Load all_resend_message_ids before using
    all_ids_raw = lead.get("all_resend_message_ids", "[]")
    try:
        all_msg_ids: list[str] = json.loads(all_ids_raw) if all_ids_raw else []
    except (json.JSONDecodeError, TypeError):
        all_msg_ids = []

    conversations: list[dict[str, Any]] = []
    for c in conversations_raw[-10:]:  # last 10
        conversations.append({
            "direction": c.get("direction", "unknown"),
            "subject": c.get("subject", ""),
            "preview": c.get("preview", "")[:100],
            "timestamp": c.get("timestamp", ""),
            "category": c.get("category"),
        })

    # Reconstruct outbound messages from all_resend_message_ids
    last_sent_ts = lead.get("last_email_sent_at", "")
    for msg_id in all_msg_ids[-10:]:  # last 10 outbound
        if not any(c.get("direction") == "outbound" and c.get("msg_id") == msg_id for c in conversations):
            conversations.append({
                "direction": "outbound",
                "subject": "Outbound email",
                "preview": f"Sent via sequence — msg_id: {msg_id[:20]}...",
                "timestamp": last_sent_ts or "",
                "category": None,
                "msg_id": msg_id,
                "source": "resend_message_ids",
            })

    return {
        "id": str(lead.get("id", "")),
        "contact": {
            "name": lead.get("name", "") or lead.get("enriched_name", "") or "",
            "email": lead.get("email", ""),
            "title": lead.get("enriched_title") or None,
            "company": lead.get("company", "") or lead.get("enriched_company", "") or "",
            "company_website": lead.get("enriched_website") or None,
            "linkedin": lead.get("enriched_linkedin") or None,
        },
        "pipeline": {
            "stage": lead.get("pipeline_stage", ""),
            "status": lead.get("mql_status", ""),
            "fit_score": int(lead.get("fit_score") or 0),
            "engagement_score": int(lead.get("engagement_score") or 0),
            "total_score": int(lead.get("total_score") or 0),
        },
        "sequence": {
            "current_step": int(lead.get("email_sequence_step", 0) or 0),
            "awaiting_reply": str(lead.get("awaiting_reply_from_us", "False")).lower() == "true",
            "last_email_sent_at": lead.get("last_email_sent_at") or None,
            "last_reply_at": lead.get("last_reply_at") or None,
            "last_msg_id": lead.get("resend_message_id") or None,
            "all_msg_ids": all_msg_ids,
        },
        "conversations": conversations,
        "tasks": lead_tasks,
        "enrichment": {
            "success": lead.get("enriched_success", "").lower() == "true",
            "team_size": lead.get("enriched_team_size") or None,
            "services": lead.get("enriched_services") or None,
            "is_agency": lead.get("enriched_is_agency", "").lower() == "true",
            "enriched_at": lead.get("enriched_at") or None,
        },
    }


def sequence_state(lead_id: str) -> dict[str, Any]:
    """Sequence position and next action recommendation for a lead.

    Args:
        lead_id: The lead's string ID.

    Returns:
        Sequence state with current_step, next_step_due, awaiting_reply,
        reply_classification, last_msg_id, is_stuck, can_advance, can_send_now.
    """
    lead = get_lead_by_id(lead_id)
    if lead is None:
        return {"error": f"Lead {lead_id} not found", "can_send_now": False, "can_advance": False}

    current_step = int(lead.get("email_sequence_step", 0) or 0)
    awaiting_reply = str(lead.get("awaiting_reply_from_us", "False")).lower() == "true"
    last_reply_at_str = lead.get("last_reply_at") or None
    all_ids_raw = lead.get("all_resend_message_ids", "[]")

    try:
        all_msg_ids: list[str] = json.loads(all_ids_raw) if all_ids_raw else []
    except (json.JSONDecodeError, TypeError):
        all_msg_ids = []

    # Is stuck? Awaiting reply and last reply > 5 days ago
    is_stuck = False
    if awaiting_reply and last_reply_at_str:
        last_reply_dt = _parse_iso_or_none(last_reply_at_str)
        if last_reply_dt:
            delta = datetime.now(timezone.utc) - last_reply_dt.replace(tzinfo=timezone.utc)
            is_stuck = delta.days >= 5

    # Parse last classification from log
    reply_classification: str | None = None
    email = lead.get("email", "")
    if email:
        convs = _parse_reply_log_for_email(email)
        for c in reversed(convs):
            if c.get("direction") == "inbound" and c.get("category"):
                reply_classification = c.get("category")
                break

    # next_step_due — based on schedule (simplified)
    next_step_due: str | None = None
    last_email_ts = lead.get("last_email_sent_at")
    if last_email_ts and not awaiting_reply:
        # Roughly: step 2 fires day 3, step 3 day 5, step 4 day 8, step 5 day 12
        step_days = {0: 0, 1: 3, 2: 5, 3: 8, 4: 12}
        if current_step in step_days:
            from datetime import timedelta
            last_dt = _parse_iso_or_none(last_email_ts)
            if last_dt:
                due_dt = last_dt + timedelta(days=step_days[current_step])
                next_step_due = due_dt.isoformat()

    can_advance = not awaiting_reply and current_step < 5
    can_send_now = not awaiting_reply and current_step >= 0

    return {
        "lead_id": str(lead_id),
        "current_step": current_step,
        "next_step_due": next_step_due,
        "awaiting_reply": awaiting_reply,
        "reply_classification": reply_classification,
        "last_msg_id": lead.get("resend_message_id") or None,
        "all_msg_ids": all_msg_ids,
        "is_stuck": is_stuck,
        "can_advance": can_advance,
        "can_send_now": can_send_now,
    }


def send_sequence_step(
    lead_id: str,
    step: int | None = None,
    body_override: str | None = None,
    allow_cold: bool = False,
) -> dict[str, Any]:
    """One-shot send of a sequence step to a lead.

    Handles: load template → build email → send via Resend with threading →
    update lead record → return result.

    Args:
        lead_id: The lead's string ID.
        step: Step to send (default: current_step + 1). Pass 1-5.
        body_override: If provided, use this body instead of the template.
        allow_cold: If False (default) and the lead is at step 0 with no prior
            outbound messages, return an error requiring explicit confirmation.
            Set True to permit cold (first) sends.

    Returns:
        {success: bool, message_id: str|None, step: int, error: str|None, warm: bool}
    """
    if is_dry_run():
        lead = get_lead_by_id(lead_id)
        if lead is None:
            return {"success": False, "step": -1, "message_id": None, "error": f"Lead {lead_id} not found", "warm": False}
        target_step = step if step is not None else int(lead.get("email_sequence_step", 0) or 0) + 1
        all_ids_raw = lead.get("all_resend_message_ids", "[]")
        try:
            all_msg_ids: list[str] = json.loads(all_ids_raw) if all_ids_raw else []
        except (json.JSONDecodeError, TypeError):
            all_msg_ids = []
        is_warm = (
            lead.get("email_sequence_step", "0") not in ("0", "-1")
            or all_msg_ids != []
        )
        return {
            "success": True,
            "step": target_step,
            "message_id": None,
            "error": None,
            "dry_run": True,
            "warm": is_warm,
            "note": f"DRY_RUN=true — would send step {target_step} to {lead.get('email')}",
        }

    lead = get_lead_by_id(lead_id)
    if lead is None:
        return {"success": False, "step": -1, "message_id": None, "error": f"Lead {lead_id} not found", "warm": False}

    # Gap 2: Cold send confirmation gate — require explicit allow_cold for first outbound
    if not allow_cold:
        all_ids_raw = lead.get("all_resend_message_ids", "[]")
        try:
            all_msg_ids: list[str] = json.loads(all_ids_raw) if all_ids_raw else []
        except (json.JSONDecodeError, TypeError):
            all_msg_ids = []
        if lead.get("email_sequence_step", "0") == "0" and all_msg_ids == []:
            return {
                "success": False,
                "step": 0,
                "message_id": None,
                "error": "Cold send requires confirmation",
                "warm": False,
            }

    email = lead.get("email", "")
    if not email:
        return {"success": False, "step": -1, "message_id": None, "error": "Lead has no email", "warm": False}

    current_step = int(lead.get("email_sequence_step", 0) or 0)
    target_step = step if step is not None else current_step + 1

    if target_step < 1 or target_step > 5:
        return {"success": False, "step": current_step, "message_id": None, "error": f"Step {target_step} out of range (1-5)", "warm": False}

    # Get template
    if body_override:
        body = body_override
        subject = f"Re: {lead.get('subject_variant', 'next step')}" if current_step > 0 else lead.get("subject_variant", "next steps")
    else:
        step_config = EMAIL_STEPS.get(target_step)
        if not step_config:
            return {"success": False, "step": target_step, "message_id": None, "error": f"No template for step {target_step}", "warm": False}
        body = step_config.get("body", "")
        subject = step_config.get("subject", "")

    # Build threading headers
    all_ids_raw = lead.get("all_resend_message_ids", "[]")
    try:
        all_msg_ids: list[str] = json.loads(all_ids_raw) if all_ids_raw else []
    except (json.JSONDecodeError, TypeError):
        all_msg_ids = []

    last_msg_id = lead.get("resend_message_id", "").strip()
    in_reply_to = last_msg_id if last_msg_id else None
    references = all_msg_ids + ([last_msg_id] if last_msg_id and last_msg_id not in all_msg_ids else [])

    # Personalization tokens
    name = lead.get("name", "") or lead.get("enriched_name", "") or "there"
    company = lead.get("company", "") or lead.get("enriched_company", "") or ""
    body = body.replace("{{name}}", name).replace("{{company}}", company)
    subject = subject.replace("{{name}}", name).replace("{{company}}", company)

    # Send
    try:
        # Lazy import to avoid RuntimeError if RESEND_API_KEY not set at import time
        from email_bud.send import send_email as _send_email
        result = _send_email(
            to=email,
            subject=subject,
            body=body,
            from_email="Rhigden <rhigden@syntolabs.xyz>",
            in_reply_to=in_reply_to,
            references=references if references else None,
        )
        msg_id = result.get("id", "") if isinstance(result, dict) else str(result)
    except Exception as e:
        return {"success": False, "step": target_step, "message_id": None, "error": str(e), "warm": False}

    # Update lead
    new_ids = all_msg_ids + ([msg_id] if msg_id else [])
    now = datetime.now(timezone.utc).isoformat()
    update_lead(
        str(lead_id),
        email_sequence_step=str(target_step),
        last_email_sent_at=now,
        awaiting_reply_from_us="True",
        resend_message_id=msg_id or "",
        all_resend_message_ids=json.dumps(new_ids),
    )

    return {
        "success": True,
        "step": target_step,
        "message_id": msg_id or None,
        "error": None,
        "warm": True,
    }


def safe_actions() -> dict[str, list[str]]:
    """Return what this agent can do autonomously vs. what needs confirmation.

    Returns:
        {autonomous: [...], requires_confirmation: [...], blocked: [...]}
    """
    return {
        "autonomous": [
            "send_sequence_step",     # reply to a lead who just replied
            "complete_task",          # mark a CRM task done
            "advance_sequence",       # move lead to next step (not cold send)
            "check_lead_card",        # inspect lead state
            "check_system_status",     # inspect system health
            "classify_reply",         # run reply classification
            "reschedule_audit",       # update audit booking time
        ],
        "requires_confirmation": [
            "send_cold_email",        # first outbound to a new lead
            "close_deal",             # mark as closed_won
            "mark_lost",              # mark as closed_lost
            "override_sequence_step",  # manually set step to arbitrary value
            "delete_lead",            # remove from CRM
            "resend_to_duplicate",    # send to a lead that's already in sequence
            "change_pipeline_stage",  # manually move stage
        ],
        "blocked": [
            "export_full_data",        # bulk export of all leads
            "change_cron",             # modify scheduling
            "delete_task",             # permanently remove a task
            "disable_webhook_server",  # turn off inbound processing
        ],
    }
