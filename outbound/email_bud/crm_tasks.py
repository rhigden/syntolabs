#!/usr/bin/env python3
"""
crm_tasks.py — Syntolabs CRM Task Layer

Minimal viable CRM backed by a JSON file. Provides a prioritized task inbox
that maps to lead data in leads.csv.

Tasks are created by:
  - reply_handler.py: BOOKING_INTENT, QUESTION, REFERRAL, NOT_INTERESTED, FOLLOW_UP
  - webhooks.py: AUDIT_BOOKED, AUDIT_REMINDER_DUE, AUDIT_NO_SHOW
  - scripts/audit_reminder.py: AUDIT_REMINDER
  - scripts/stale_check.py: STALE_FOLLOW_UP

Usage:
    from email_bud.crm_tasks import create_task, get_tasks, complete_task, delete_task
"""

from __future__ import annotations

from email_bud.fcntl_compat import flock, LOCK_SH, LOCK_EX, LOCK_NB, LOCK_UN
import json
import logging
import os
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Literal

from email_bud.shared.base import is_dry_run

_log = logging.getLogger(__name__)

# ── File ───────────────────────────────────────────────────────────────────────

_TASKS_FILE = Path(__file__).parent / "data" / "crm_tasks.json"

# ── Types ─────────────────────────────────────────────────────────────────────

TaskType = Literal[
    "BOOKING_INTENT",
    "QUESTION",
    "REFERRAL",
    "NOT_INTERESTED",
    "FOLLOW_UP",
    "AUDIT_REMINDER",
    "AUDIT_REMINDER_DUE",
    "AUDIT_NO_SHOW",
    "STALE_FOLLOW_UP",
    "PIPELINE_ALERT",
]

TaskPriority = Literal["urgent", "normal", "low"]


# ── SLA Thresholds (hours) ───────────────────────────────────────────────────

_SLA_HOURS: dict[TaskType, int | None] = {
    "BOOKING_INTENT": 2,
    "QUESTION": 4,
    "REFERRAL": 4,
    "NOT_INTERESTED": None,  # no SLA, just log
    "FOLLOW_UP": 24,
    "AUDIT_REMINDER": 1,  # send within 1 hour of reminder becoming due
    "AUDIT_REMINDER_DUE": 1,
    "AUDIT_NO_SHOW": 2,
    "STALE_FOLLOW_UP": 24,
    "PIPELINE_ALERT": 4,
}


# ── Priority Derivation ──────────────────────────────────────────────────────

def _derive_priority(task_type: TaskType) -> TaskPriority:
    urgent = {"BOOKING_INTENT", "AUDIT_NO_SHOW", "PIPELINE_ALERT"}
    normal = {"QUESTION", "REFERRAL", "FOLLOW_UP", "AUDIT_REMINDER", "AUDIT_REMINDER_DUE", "STALE_FOLLOW_UP"}
    if task_type in urgent:
        return "urgent"
    if task_type in normal:
        return "normal"
    return "low"


# ── File I/O ─────────────────────────────────────────────────────────────────

def _load_tasks() -> list[dict[str, Any]]:
    if not _TASKS_FILE.exists():
        return []
    try:
        with open(_TASKS_FILE, "r", encoding="utf-8") as f:
            flock(f.fileno(), LOCK_SH)
            try:
                return json.loads(f.read())
            finally:
                flock(f.fileno(), LOCK_UN)
    except (json.JSONDecodeError, OSError) as e:
        _log.warning(f"[CRM TASKS] Failed to load tasks: {e}")
        return []


def _save_tasks(tasks: list[dict[str, Any]]) -> None:
    import tempfile
    try:
        _TASKS_FILE.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_path = tempfile.mkstemp(
            dir=_TASKS_FILE.parent, suffix=".json"
        )
        try:
            os.write(fd, json.dumps(tasks, indent=2).encode("utf-8"))
            os.fsync(fd)
            os.close(fd)
            os.rename(tmp_path, _TASKS_FILE)
        except Exception:
            os.close(fd)
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)
            raise
    except OSError as e:
        _log.error(f"[CRM TASKS] Failed to save tasks: {e}")


# ── Task CRUD ─────────────────────────────────────────────────────────────────

def create_task(
    task_type: TaskType,
    lead_id: str,
    email: str,
    name: str | None = None,
    company: str | None = None,
    note: str = "",
    extra_fields: dict[str, Any] | None = None,
) -> dict[str, Any] | None:
    """Create a new CRM task.

    Args:
        task_type: Category of the task.
        lead_id: Lead ID from leads.csv.
        email: Lead's email address.
        name: Lead's full name (optional).
        company: Lead's company (optional).
        note: Human-readable note describing the task.
        extra_fields: Additional fields to store on the task.

    Returns:
        The created task dict, or None if dry-run.
    """
    if is_dry_run():
        _log.info(f"[DRY RUN] Would create CRM task: [{task_type}] lead={lead_id} {email}")
        return None

    now = datetime.now(timezone.utc)
    sla_hours = _SLA_HOURS.get(task_type)
    due = None
    if sla_hours is not None:
        due = (now + timedelta(hours=sla_hours)).isoformat()

    task: dict[str, Any] = {
        "id": str(uuid.uuid4()),
        "type": task_type,
        "priority": _derive_priority(task_type),
        "lead_id": str(lead_id),
        "email": email,
        "name": name or "",
        "company": company or "",
        "note": note,
        "status": "open",
        "created_at": now.isoformat(),
        "due_at": due,
        "completed_at": None,
        "completed_by": None,
    }
    if extra_fields:
        task["extra"] = extra_fields

    tasks = _load_tasks()

    # Deduplicate: if an open task of the same type+lead already exists, skip
    for existing in tasks:
        if (
            existing.get("type") == task_type
            and existing.get("lead_id") == str(lead_id)
            and existing.get("status") == "open"
        ):
            _log.info(f"[CRM TASKS] Skipping duplicate open task: [{task_type}] lead={lead_id}")
            return existing  # return existing, not new

    # Cooldown: skip if same type+lead was completed within 4 hours
    cooldown_hours = 4
    cooldown_cutoff = now - timedelta(hours=cooldown_hours)
    for existing in tasks:
        if (
            existing.get("type") == task_type
            and existing.get("lead_id") == str(lead_id)
            and existing.get("status") == "completed"
        ):
            completed_at = existing.get("completed_at", "")
            if completed_at:
                try:
                    completed_dt = datetime.fromisoformat(completed_at)
                    if completed_dt > cooldown_cutoff:
                        _log.info(f"[CRM TASKS] Cooldown: [{task_type}] lead={lead_id} completed {completed_at}")
                        return existing
                except ValueError:
                    pass

    tasks.append(task)
    _save_tasks(tasks)

    due_str = f" (due {due[:16]})" if due else ""
    _log.info(f"[CRM TASKS] Created [{task_type}] priority={task['priority']}{due_str} lead={lead_id} {email}")

    return task


def get_tasks(
    status: str | None = None,
    task_type: TaskType | None = None,
    priority: TaskPriority | None = None,
    limit: int | None = None,
) -> list[dict[str, Any]]:
    """Fetch CRM tasks, optionally filtered.

    Args:
        status: Filter by status ("open", "completed"). None = all.
        task_type: Filter by task type. None = all.
        priority: Filter by priority ("urgent", "normal", "low"). None = all.
        limit: Return at most N tasks, ordered by priority then due_at.

    Returns:
        List of task dicts, newest first within each priority band.
    """
    tasks = _load_tasks()

    if status:
        tasks = [t for t in tasks if t.get("status") == status]
    if task_type:
        tasks = [t for t in tasks if t.get("type") == task_type]
    if priority:
        tasks = [t for t in tasks if t.get("priority") == priority]

    # Sort: urgent first, then by due_at (soonest first), then by created_at
    def sort_key(t: dict[str, Any]) -> tuple[int, float, str]:
        pri_order = {"urgent": 0, "normal": 1, "low": 2}
        p = pri_order.get(t.get("priority", "normal"), 1)
        due_str = t.get("due_at") or "9999"
        try:
            due_ts = datetime.fromisoformat(due_str).timestamp()
        except (ValueError, TypeError):
            due_ts = float("inf")
        created = t.get("created_at", "")
        return (p, due_ts, created)

    tasks.sort(key=sort_key)

    if limit:
        tasks = tasks[:limit]

    return tasks


def complete_task(task_id: str, completed_by: str = "system") -> bool:
    """Mark a task as completed.

    Args:
        task_id: The task UUID.
        completed_by: Who completed it (default "system").

    Returns:
        True if found and updated, False otherwise.
    """
    tasks = _load_tasks()
    now = datetime.now(timezone.utc).isoformat()
    for t in tasks:
        if t.get("id") == task_id and t.get("status") == "open":
            t["status"] = "completed"
            t["completed_at"] = now
            t["completed_by"] = completed_by
            _save_tasks(tasks)
            _log.info(f"[CRM TASKS] Completed task {task_id} by {completed_by}")
            return True
    return False


def delete_task(task_id: str) -> bool:
    """Permanently remove a task.

    Args:
        task_id: The task UUID.

    Returns:
        True if found and removed, False otherwise.
    """
    tasks = _load_tasks()
    before = len(tasks)
    tasks = [t for t in tasks if t.get("id") != task_id]
    if len(tasks) < before:
        _save_tasks(tasks)
        _log.info(f"[CRM TASKS] Deleted task {task_id}")
        return True
    return False


def clear_completed(days_old: int = 7) -> int:
    """Remove completed tasks older than N days.

    Args:
        days_old: Delete completed tasks older than this many days.

    Returns:
        Number of tasks removed.
    """
    tasks = _load_tasks()
    cutoff = datetime.now(timezone.utc) - timedelta(days=days_old)
    remaining, removed = [], 0
    for t in tasks:
        if t.get("status") == "completed":
            completed_at = t.get("completed_at", "")
            if completed_at:
                try:
                    dt = datetime.fromisoformat(completed_at)
                    if dt < cutoff:
                        removed += 1
                        continue
                except ValueError:
                    pass
        remaining.append(t)
    if removed:
        _save_tasks(remaining)
        _log.info(f"[CRM TASKS] Cleared {removed} completed tasks older than {days_old} days")
    return removed


# ── Summary ───────────────────────────────────────────────────────────────────

def get_summary() -> dict[str, Any]:
    """Return a human-readable task summary for logging/display."""
    all_tasks = _load_tasks()
    open_tasks = [t for t in all_tasks if t.get("status") == "open"]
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
            except ValueError:
                pass

    return {
        "total": len(all_tasks),
        "open": len(open_tasks),
        "completed": len(all_tasks) - len(open_tasks),
        "urgent": len(urgent),
        "overdue": len(overdue),
    }
