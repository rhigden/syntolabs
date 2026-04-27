#!/usr/bin/env python3
"""
stale_check.py — Syntolabs Stale Lead Checker

Cron-ready script that finds leads stuck in SQL / Opportunity / Proposal stages
past their stale thresholds and creates FOLLOW_UP CRM tasks or advances stages.

Thresholds (per ops/revops/pipeline-stages.md):
  - SQL: 7 days no audit booked  → FOLLOW_UP task ("SQL stale: 7 days no audit")
  - SQL: 14 days no audit booked → final FOLLOW_UP task, then pipeline_stage="cold_lead"
  - Opportunity: 14 days no proposal → FOLLOW_UP task
  - Proposal: 14 days → FOLLOW_UP task
  - Proposal: 28 days → closed_lost task

Usage:
    python3 email_bud/cli/stale_check.py
    DRY_RUN=true python3 email_bud/cli/stale_check.py

Cron example (hourly):
    0 * * * * cd ~/Desktop/system && .venv/bin/python3 email_bud/cli/stale_check.py
"""

from __future__ import annotations

import logging
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

# Venv enforcement
_VENV_PY = Path(__file__).parent.parent.parent / ".venv" / "bin" / "python3"
if _VENV_PY.exists() and sys.executable != str(_VENV_PY):
    import subprocess

    result = subprocess.run([str(_VENV_PY), __file__] + sys.argv[1:])
    raise SystemExit(result.returncode)

from dotenv import load_dotenv

load_dotenv(Path(__file__).parent.parent.parent / ".env")

_root = str(Path(__file__).parent.parent.parent)
if _root not in sys.path:
    sys.path.insert(0, _root)

from email_bud.data import get_all_leads, update_lead
from email_bud.crm_tasks import create_task
from email_bud.shared.base import is_dry_run


def _now():
    return datetime.now(timezone.utc)


DRY_RUN = is_dry_run()

DATA_DIR = Path(__file__).parent.parent / "data"
STALE_LOG = DATA_DIR / "stale_check.log"

_file_handler = logging.FileHandler(STALE_LOG, encoding="utf-8")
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

# ── Thresholds (days) ─────────────────────────────────────────────────────────

THRESHOLDS = {
    "sql": {
        "follow_up_1": 7,
        "final_follow_up": 14,
    },
    "opportunity": {
        "follow_up": 14,
    },
    "proposal": {
        "follow_up": 14,
        "closed_lost": 28,
    },
}

# ── Helpers ────────────────────────────────────────────────────────────────────


def _days_in_stage(lead: dict[str, str]) -> int | None:
    """Return days since last_stage_change_at, or None if field not set."""
    ts = lead.get("last_stage_change_at", "").strip()
    if not ts or ts in ("", "None"):
        return None
    try:
        dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
        return (_now() - dt.replace(tzinfo=None)).days
    except (ValueError, TypeError):
        return None


def _has_open_task(lead_id: str, task_type: str) -> bool:
    """Return True if lead already has an open task of this type."""
    from email_bud.crm_tasks import get_tasks

    tasks = get_tasks(status="open", task_type=task_type)
    return any(str(t.get("lead_id")) == str(lead_id) for t in tasks)


def _days_since(field: str, lead: dict[str, str]) -> int | None:
    """Return days since a given ISO timestamp field."""
    ts = lead.get(field, "").strip()
    if not ts or ts in ("", "None"):
        return None
    try:
        dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
        return (_now() - dt.replace(tzinfo=None)).days
    except (ValueError, TypeError):
        return None


# ── Per-Stage Handlers ────────────────────────────────────────────────────────


def _check_sql(lead: dict[str, str], results: dict[str, int]) -> None:
    """Check SQL stage for stale leads."""
    days = _days_in_stage(lead)
    if days is None:
        log.debug(f"[{lead['id']}] SQL: no last_stage_change_at, skipping")
        return

    final_threshold = THRESHOLDS["sql"]["final_follow_up"]
    follow_up_1_threshold = THRESHOLDS["sql"]["follow_up_1"]

    if days >= final_threshold:
        # Final follow-up, then mark cold_lead
        if not _has_open_task(lead["id"], "STALE_FOLLOW_UP"):
            create_task(
                task_type="STALE_FOLLOW_UP",
                lead_id=lead["id"],
                email=lead.get("email", ""),
                name=lead.get("name", ""),
                company=lead.get("company", ""),
                note=f"SQL stale: {days} days no audit booked — final follow-up before archiving",
            )
            results["tasks_created"] += 1
            log.info(f"[{lead['id']}] SQL: {days}d stale — final FOLLOW_UP task created")
        else:
            log.info(f"[{lead['id']}] SQL: {days}d stale, task exists — marking cold_lead")

        if not DRY_RUN:
            update_lead(
                lead["id"],
                pipeline_stage="cold_lead",
                last_stage_change_at=_now().isoformat(),
            )
            results["stage_advances"] += 1
            log.info(f"[{lead['id']}] SQL → cold_lead (was {days}d stale)")

    elif days >= follow_up_1_threshold:
        if not _has_open_task(lead["id"], "STALE_FOLLOW_UP"):
            create_task(
                task_type="STALE_FOLLOW_UP",
                lead_id=lead["id"],
                email=lead.get("email", ""),
                name=lead.get("name", ""),
                company=lead.get("company", ""),
                note=f"SQL stale: {days} days no audit booked",
            )
            results["tasks_created"] += 1
            log.info(f"[{lead['id']}] SQL: {days}d stale — FOLLOW_UP task created")
        else:
            log.debug(f"[{lead['id']}] SQL: {days}d stale, open task exists, skipping")


def _check_opportunity(lead: dict[str, str], results: dict[str, int]) -> None:
    """Check Opportunity stage for stale leads (14d no proposal)."""
    days = _days_in_stage(lead)
    if days is None:
        return

    threshold = THRESHOLDS["opportunity"]["follow_up"]
    if days >= threshold:
        if not _has_open_task(lead["id"], "STALE_FOLLOW_UP"):
            create_task(
                task_type="STALE_FOLLOW_UP",
                lead_id=lead["id"],
                email=lead.get("email", ""),
                name=lead.get("name", ""),
                company=lead.get("company", ""),
                note=f"Opportunity stale: {days} days no proposal sent",
            )
            results["tasks_created"] += 1
            log.info(f"[{lead['id']}] Opportunity: {days}d stale — FOLLOW_UP task created")
        else:
            log.debug(f"[{lead['id']}] Opportunity: {days}d stale, open task exists, skipping")


def _check_proposal(lead: dict[str, str], results: dict[str, int]) -> None:
    """Check Proposal stage for stale leads."""
    days = _days_in_stage(lead)
    if days is None:
        return

    closed_lost_threshold = THRESHOLDS["proposal"]["closed_lost"]
    follow_up_threshold = THRESHOLDS["proposal"]["follow_up"]

    if days >= closed_lost_threshold:
        if not DRY_RUN:
            update_lead(
                lead["id"],
                status="closed_lost",
                pipeline_stage="closed_lost",
                closed_lost_at=_now().isoformat(),
                loss_reason="no_response",
                last_stage_change_at=_now().isoformat(),
            )
            results["stage_advances"] += 1
            log.info(f"[{lead['id']}] Proposal → closed_lost (was {days}d stale)")
        else:
            log.info(f"[{lead['id']}] Proposal: {days}d stale — would move to closed_lost")
    elif days >= follow_up_threshold:
        if not _has_open_task(lead["id"], "STALE_FOLLOW_UP"):
            create_task(
                task_type="STALE_FOLLOW_UP",
                lead_id=lead["id"],
                email=lead.get("email", ""),
                name=lead.get("name", ""),
                company=lead.get("company", ""),
                note=f"Proposal stale: {days} days no response",
            )
            results["tasks_created"] += 1
            log.info(f"[{lead['id']}] Proposal: {days}d stale — FOLLOW_UP task created")
        else:
            log.debug(f"[{lead['id']}] Proposal: {days}d stale, open task exists, skipping")


# ── Main ──────────────────────────────────────────────────────────────────────


def run() -> dict[str, int]:
    results = {"checked": 0, "tasks_created": 0, "stage_advances": 0, "errors": 0}

    all_leads = get_all_leads()

    for lead in all_leads:
        status = lead.get("status", "").strip().lower()
        stage = lead.get("pipeline_stage", "").strip().lower()

        # Only check active pipeline stages
        if stage not in ("sql", "opportunity", "proposal"):
            continue

        # Skip if audit is already completed (Opportunity/Proposal shouldn't be stale after audit)
        if lead.get("audit_completed_at", "").strip() not in ("", "None"):
            continue

        results["checked"] += 1

        try:
            if stage == "sql":
                _check_sql(lead, results)
            elif stage == "opportunity":
                _check_opportunity(lead, results)
            elif stage == "proposal":
                _check_proposal(lead, results)
        except Exception as e:
            log.error(f"[{lead['id']}] Error checking stale: {e}")
            results["errors"] += 1

    return results


def main() -> None:
    log.info(f"{'=' * 60}")
    log.info(f"Syntolabs Stale Check — {_now().isoformat()}")
    log.info(f"DRY_RUN={DRY_RUN}")
    log.info(f"{'=' * 60}")

    if DRY_RUN:
        log.info("DRY RUN — no tasks will be created, no stages will change")

    results = run()

    log.info(f"{'=' * 60}")
    log.info(
        f"Done — checked={results['checked']}  tasks_created={results['tasks_created']}  "
        f"stage_advances={results['stage_advances']}  errors={results['errors']}"
    )
    log.info(f"{'=' * 60}")


if __name__ == "__main__":
    main()
