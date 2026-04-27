#!/usr/bin/env python3
"""Local REST API for the River of Money command center.

Exposes read-only views of the CRM data layer. Auth via X-API-KEY header.
"""

from __future__ import annotations

import csv
from email_bud.fcntl_compat import flock, LOCK_SH, LOCK_EX, LOCK_NB, LOCK_UN
import json
import os
from datetime import datetime, timedelta, timezone
from functools import wraps
from pathlib import Path

from flask import Blueprint, jsonify, request

api_bp = Blueprint("api", __name__, url_prefix="/api")

_API_KEY = os.getenv("RIVER_API_KEY", os.getenv("WEBHOOK_AUTH_TOKEN", ""))
_API_PORT = int(os.getenv("API_PORT", "5001"))


def require_api_key(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        key = request.headers.get("X-API-KEY", "")
        if _API_KEY and key != _API_KEY:
            return jsonify({"error": "Unauthorized"}), 401
        return f(*args, **kwargs)
    return decorated


LEADS_PATH = Path(__file__).parent / "data" / "leads.csv"
TASKS_PATH = Path(__file__).parent / "data" / "crm_tasks.json"


def _normalize_stage(stage: str) -> str:
    """Normalize pipeline stage to lowercase key."""
    s = stage.lower()
    mapping = {"mql": "mql", "sql": "sql", "lead": "lead",
               "opportunity": "opportunity", "proposal": "proposal",
               "closed won": "closed_won", "closed_won": "closed_won",
               "closed lost": "closed_lost", "closed_lost": "closed_lost",
               "cold lead": "cold_lead", "cold_lead": "cold_lead"}
    return mapping.get(s, s)


def _load_csv_leads() -> list[dict]:
    """Load leads from CSV with shared lock."""
    if not LEADS_PATH.exists():
        return []
    with open(LEADS_PATH, "r", encoding="utf-8") as f:
        flock(f.fileno(), LOCK_SH)
        try:
            return list(csv.DictReader(f))
        finally:
            flock(f.fileno(), LOCK_UN)


def _load_tasks() -> list[dict]:
    if not TASKS_PATH.exists():
        return []
    with open(TASKS_PATH, "r", encoding="utf-8") as f:
        flock(f.fileno(), LOCK_SH)
        try:
            return json.load(f)
        finally:
            flock(f.fileno(), LOCK_UN)


@api_bp.route("/health", methods=["GET"])
def health():
    return jsonify({"ok": True, "port": _API_PORT})


@api_bp.route("/pipeline", methods=["GET"])
@require_api_key
def pipeline():
    """Return leads grouped by pipeline_stage with totals."""
    leads = _load_csv_leads()
    stages = [
        "lead", "mql", "sql", "opportunity", "proposal",
        "closed_won", "closed_lost", "cold_lead"
    ]
    result = {s: [] for s in stages}
    totals = {"value": 0, "count": 0}
    now = datetime.now(timezone.utc)

    for lead in leads:
        raw_stage = lead.get("pipeline_stage", "lead")
        stage = _normalize_stage(raw_stage)
        if stage not in result:
            result[stage] = []
        card = {
            "id": lead.get("id", ""),
            "name": lead.get("name", ""),
            "company": lead.get("company", ""),
            "email": lead.get("email", ""),
            "value": float(lead.get("proposal_value") or 0),
            "last_contact": lead.get("last_email_sent_at") or lead.get("last_response_at", ""),
            "stage_changed": lead.get("last_stage_change_at", ""),
            "fit_score": int(lead.get("fit_score") or 0),
            "engagement_score": int(lead.get("engagement_score") or 0),
            "status": lead.get("status", ""),
            "mql_status": lead.get("mql_status", ""),
        }
        result[stage].append(card)
        if stage == "closed_won":
            totals["value"] += card["value"]
            totals["count"] += 1

    total_closed = len(result["closed_won"]) + len(result["closed_lost"])
    win_rate = (totals["count"] / total_closed * 100) if total_closed > 0 else 0

    won_leads = [l for l in leads if l.get("pipeline_stage") == "closed_won"]
    days_since_win = None
    if won_leads:
        latest = max(
            won_leads,
            key=lambda l: l.get("closed_won_at", "") or ""
        )
        closed_at = latest.get("closed_won_at", "")
        if closed_at:
            try:
                closed_dt = datetime.fromisoformat(closed_at.replace("Z", "+00:00"))
                days_since_win = (now - closed_dt).days
            except (ValueError, OSError):
                days_since_win = None

    week_ago = (now - timedelta(days=7)).isoformat()
    weekly_outreach = sum(
        1 for l in leads
        if l.get("last_email_sent_at", "") > week_ago
    )

    return jsonify({
        "stages": result,
        "totals": totals,
        "winRate": round(win_rate, 1),
        "daysSinceLastWin": days_since_win,
        "weeklyOutreach": weekly_outreach,
    })


@api_bp.route("/metrics", methods=["GET"])
@require_api_key
def metrics():
    """Return aggregate business metrics."""
    leads = _load_csv_leads()
    now = datetime.now(timezone.utc)

    active_stages = {"lead", "mql", "sql", "opportunity", "proposal"}
    pipeline_value = sum(
        float(l.get("proposal_value") or 0)
        for l in leads
        if _normalize_stage(l.get("pipeline_stage", "")) in active_stages
    )

    mql_count = sum(1 for l in leads if _normalize_stage(l.get("pipeline_stage", "")) in ("mql", "sql", "opportunity", "proposal"))

    week_ago = (now - timedelta(days=7)).isoformat()
    weekly_outreach = sum(1 for l in leads if l.get("last_email_sent_at", "") > week_ago)
    weekly_replies = sum(1 for l in leads if l.get("last_response_at", "") > week_ago)

    won_leads = [l for l in leads if _normalize_stage(l.get("pipeline_stage", "")) == "closed_won"]
    days_since_win = None
    if won_leads:
        latest = max(won_leads, key=lambda l: l.get("closed_won_at", "") or "")
        closed_at = latest.get("closed_won_at", "")
        if closed_at:
            try:
                days_since_win = (now - datetime.fromisoformat(closed_at.replace("Z", "+00:00"))).days
            except (ValueError, OSError):
                days_since_win = None

    return jsonify({
        "pipelineValue": pipeline_value,
        "mqlCount": mql_count,
        "weeklyOutreach": weekly_outreach,
        "weeklyReplies": weekly_replies,
        "daysSinceLastWin": days_since_win,
        "totalLeads": len(leads),
    })


@api_bp.route("/tasks", methods=["GET"])
@require_api_key
def tasks():
    """Return CRM tasks, optionally filtered by due date."""
    tasks_list = _load_tasks()
    due_filter = request.args.get("due")

    now = datetime.now(timezone.utc)
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    today_end = today_start + timedelta(days=1)

    filtered = []
    for t in tasks_list:
        if t.get("status") != "open":
            continue
        if due_filter == "today":
            due_str = t.get("due_at", "")
            if due_str:
                try:
                    due_dt = datetime.fromisoformat(due_str.replace("Z", "+00:00"))
                    if not (today_start <= due_dt < today_end):
                        continue
                except (ValueError, OSError):
                    continue
            else:
                continue
        filtered.append(t)

    priority_order = {"urgent": 0, "normal": 1, "low": 2}
    filtered.sort(key=lambda t: (
        priority_order.get(t.get("priority", "normal"), 1),
        t.get("due_at") or "9999"
    ))

    return jsonify({"tasks": filtered})


@api_bp.route("/leads/<lead_id>", methods=["GET"])
@require_api_key
def lead_detail(lead_id: str):
    """Return full details for one lead (read-only)."""
    leads = _load_csv_leads()
    for lead in leads:
        if lead.get("id") == lead_id:
            return jsonify(dict(lead))
    return jsonify({"error": "Lead not found"}), 404