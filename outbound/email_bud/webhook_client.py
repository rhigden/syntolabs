"""
Webhook Client — Reads events from Cloudflare Worker instead of local server.
Replaces local webhook log polling.

Usage:
    from email_bud.webhook_client import get_recent_events
    events = get_recent_events(since_hours=1)
"""

import json
import logging
import os
from datetime import datetime, timedelta, timezone

import requests

_log = logging.getLogger(__name__)

WORKER_URL = os.getenv("WEBHOOK_WORKER_URL", "").rstrip("/")


def _since_ts(hours: int = 1) -> int:
    """Timestamp in ms for N hours ago."""
    dt = datetime.now(timezone.utc) - timedelta(hours=hours)
    return int(dt.timestamp() * 1000)


def get_recent_events(since_hours: int = 1, limit: int = 100) -> list[dict]:
    """Fetch recent webhook events from Cloudflare Worker."""
    if not WORKER_URL:
        _log.warning("WEBHOOK_WORKER_URL not set — cannot fetch events")
        return []

    since = _since_ts(since_hours)
    url = f"{WORKER_URL}/events?since={since}&limit={limit}"

    try:
        resp = requests.get(url, timeout=15)
        resp.raise_for_status()
        return resp.json()
    except Exception as exc:
        _log.warning(f"Failed to fetch events: {exc}")
        return []


def get_opens(since_hours: int = 1) -> set[str]:
    """Return set of email IDs that were opened."""
    events = get_recent_events(since_hours=since_hours)
    return {
        e["email"]
        for e in events
        if e.get("type") == "email.opened" or e.get("source") == "pixel"
    }


def get_clicks(since_hours: int = 1) -> set[str]:
    """Return set of email IDs that were clicked."""
    events = get_recent_events(since_hours=since_hours)
    return {e["email"] for e in events if e.get("type") == "email.clicked"}


def get_delivered(since_hours: int = 1) -> set[str]:
    """Return set of email IDs that were delivered."""
    events = get_recent_events(since_hours=since_hours)
    return {e["email"] for e in events if e.get("type") == "email.delivered"}


def get_bounces(since_hours: int = 1) -> set[str]:
    """Return set of email IDs that bounced."""
    events = get_recent_events(since_hours=since_hours)
    return {e["email"] for e in events if e.get("type") == "email.bounced"}


def health_check() -> bool:
    """Check if worker is reachable."""
    if not WORKER_URL:
        return False
    try:
        resp = requests.get(f"{WORKER_URL}/health", timeout=5)
        return resp.status_code == 200
    except Exception:
        return False
