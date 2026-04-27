#!/usr/bin/env python3
"""
replay_webhooks.py — Webhook Redundancy Replayer

Reads email_bud/data/webhook_log.jsonl and processes any webhook payloads
that weren't successfully applied to leads.csv (e.g., webhook server was down,
network blip, etc.).

Usage:
    python3 scripts/replay_webhooks.py              # process all unprocessed
    python3 scripts/replay_webhooks.py --dry-run    # preview only
    python3 scripts/replay_webhooks.py --limit 50  # process first 50
    python3 scripts/replay_webhooks.py --since "2026-03-27T00:00:00"  # only recent
"""

from __future__ import annotations

import json
import logging
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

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

from email_bud.data import get_lead_by_email, update_lead

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)-8s %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
log = logging.getLogger(__name__)

# NOTE: datetime.now() used at each call site instead of a module-level constant
# to avoid stale timestamps in long-running replay sessions

WEBHOOK_LOG = Path(__file__).parent.parent / "data" / "webhook_log.jsonl"
PROCESSED_LOG = Path(__file__).parent.parent / "data" / "webhook_processed.jsonl"
PROCESSED_IDS_FILE = Path(__file__).parent.parent / "data" / "webhook_processed_ids.json"


def _load_processed_ids() -> dict[str, float]:
    """Load processed webhook IDs as {event_id: timestamp} dict.

    Matches the format written by webhooks.py: {event_id: float_timestamp}.
    """
    if not PROCESSED_IDS_FILE.exists():
        return {}
    try:
        data = json.loads(PROCESSED_IDS_FILE.read_text())
        if isinstance(data, dict):
            return data
        # Legacy format was a list — convert to dict with 0.0 timestamps
        if isinstance(data, list):
            return {str(k): 0.0 for k in data}
        return {}
    except Exception as _exc:
        log.warning("Error (returning fallback): %s", _exc)
        return {}


def _save_processed_ids(ids: dict[str, float]) -> None:
    """Persist processed webhook IDs as {event_id: timestamp}, pruning entries older than 24 hours."""
    cutoff = datetime.now().timestamp() - 86400  # 24-hour TTL matching webhooks.py
    pruned = {k: v for k, v in ids.items() if v > cutoff or v == 0.0}
    PROCESSED_IDS_FILE.parent.mkdir(parents=True, exist_ok=True)
    PROCESSED_IDS_FILE.write_text(json.dumps(pruned, indent=2))


def _build_event_id(entry: dict[str, Any]) -> str:
    """Build a stable ID for a webhook entry to track what's been processed.

    Uses: ts + source + type + a hash of the payload.
    """
    import hashlib
    ts = entry.get("ts", "")
    source = entry.get("source", "")
    etype = entry.get("type", "")
    payload_str = json.dumps(entry.get("payload", {}), sort_keys=True, default=str)
    short_hash = hashlib.md5(payload_str.encode()).hexdigest()[:8]
    return f"{ts}::{source}::{etype}::{short_hash}"


def _process_email_received(entry: dict[str, Any]) -> str | None:
    """Process an email.received entry from the log.

    Returns a description of what was done, or None if skipped.
    """
    payload = entry.get("payload", {})
    data = payload.get("data", {})
    from_raw = data.get("from_", "") or data.get("from", "")
    if not from_raw:
        return None

    # Strip display name
    from_email = from_raw.lower()
    if "<" in from_email:
        from_email = from_email.split("<")[-1].strip(">")

    email_id = data.get("email_id", "")
    body = data.get("body", "") or ""

    if "unsubscribe" in body.lower():
        action = "unsubscribe"
    else:
        action = "replied"

    lead = get_lead_by_email(from_email)
    if not lead:
        return f"lead not found for {from_email}"

    lead_id = str(lead["id"])

    import re
    ooo_return_date = ""
    if re.search(r"\b(out of office|away until|back on|returning|will be out)\b", body.lower()):
        m = re.search(r"(?:back|return|until|returning)[:\s]+(\w+ \d+|\d+/\d+|\w+ \d+\w+)", body, re.IGNORECASE)
        ooo_return_date = m.group(1) if m else ""

    update_fields = {
        "status": "suppressed" if action == "unsubscribe" else "replied",
        "email_sequence_step": -1,
        "last_reply_at": datetime.now().isoformat(),
        "last_reply_email_id": email_id,
    }
    if ooo_return_date:
        update_fields["ooo_return_date"] = ooo_return_date

    update_lead(lead_id, **update_fields)

    msg = f"[{lead_id}] {from_email} → {action}"
    if ooo_return_date:
        msg += f" (OOO return: {ooo_return_date})"
    return msg


def _process_calendly(entry: dict[str, Any]) -> str | None:
    """Process a Calendly invitee.created entry."""
    payload = entry.get("payload", {})
    invitee = payload.get("invitee", {})
    email = (invitee.get("email") or "").lower()
    if not email:
        return None

    lead = get_lead_by_email(email)
    if not lead:
        return f"lead not found for {email}"

    lead_id = str(lead["id"])
    update_lead(lead_id, status="replied", audit_booked_at=datetime.now().isoformat(), pipeline_stage="SQL")
    return f"[{lead_id}] {email} → SQL (Calendly booked)"


def run(dry_run: bool = False, limit: int | None = None,
        since: datetime | None = None) -> dict[str, int]:
    """Replay all unprocessed webhook entries.

    Args:
        dry_run: If True, process nothing, just report what would happen
        limit: Maximum number of entries to process
        since: Only process entries after this timestamp

    Returns:
        dict with counts: processed, skipped, errors
    """
    results = {"processed": 0, "skipped": 0, "errors": 0}

    if not WEBHOOK_LOG.exists():
        log.info("No webhook log found — nothing to replay.")
        return results

    processed_ids = _load_processed_ids()
    new_processed_ids: dict[str, float] = {}

    # Load main handler's processed Svix IDs to avoid replaying already-processed events
    _MAIN_PROCESSED_FILE = Path(__file__).parent.parent / "data" / "webhook_processed_ids.json"
    main_processed_svix: set[str] = set()
    if _MAIN_PROCESSED_FILE.exists():
        try:
            data = json.loads(_MAIN_PROCESSED_FILE.read_text())
            if isinstance(data, dict):
                main_processed_svix = set(data.keys())
            elif isinstance(data, list):
                main_processed_svix = set(data)
        except Exception:
            pass

    entries_to_process: list[tuple[dict[str, Any], str]] = []

    with open(WEBHOOK_LOG, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                entry = json.loads(line)
            except Exception as e:
                log.warning(f"Failed to parse JSONL line: {e}")
                continue

            event_id = _build_event_id(entry)
            if event_id in processed_ids or event_id in new_processed_ids:
                continue

            # Cross-check: if this event was already processed by the main webhook handler, skip
            svix_id = entry.get("svix_id", "") or entry.get("payload", {}).get("svix_id", "")
            if svix_id and svix_id in main_processed_svix:
                continue

            if since:
                try:
                    entry_ts = datetime.fromisoformat(entry.get("ts", "").replace("Z", "+00:00"))
                    entry_ts = entry_ts.replace(tzinfo=None)
                    if entry_ts < since:
                        continue
                except Exception as _exc:

                    log.warning("Suppressed error: %s", _exc)
            entries_to_process.append((entry, event_id))

    if limit:
        entries_to_process = entries_to_process[:limit]

    log.info(f"Found {len(entries_to_process)} unprocessed webhook entries to replay.")

    for entry, event_id in entries_to_process:
        etype = entry.get("type", "")
        source = entry.get("source", "")
        ts = entry.get("ts", "")

        try:
            if source == "calendly":
                msg = _process_calendly(entry)
            elif etype == "email.received":
                msg = _process_email_received(entry)
            else:
                msg = None  # skip unhandled types

            if msg:
                log.info(f"[REPLAY] {msg}")
                if not dry_run:
                    new_processed_ids[event_id] = datetime.now().timestamp()
                    results["processed"] += 1
            else:
                results["skipped"] += 1

        except Exception as e:
            log.error(f"[REPLAY ERROR] {event_id}: {e}")
            results["errors"] += 1

    if not dry_run:
        all_ids = {**processed_ids, **new_processed_ids}
        _save_processed_ids(all_ids)
        log.info(f"Saved {len(new_processed_ids)} new processed IDs. Total: {len(all_ids)}")

    return results


def main() -> None:
    import argparse
    parser = argparse.ArgumentParser(description="Replay missed webhooks from JSONL log")
    parser.add_argument("--dry-run", action="store_true", help="Preview without applying changes")
    parser.add_argument("--limit", type=int, default=None, help="Max entries to process")
    parser.add_argument("--since", type=str, default=None,
                        help="ISO timestamp — only process entries after this time")
    args = parser.parse_args()

    since = None
    if args.since:
        try:
            since = datetime.fromisoformat(args.since.replace("Z", "+00:00"))
            since = since.replace(tzinfo=None)
        except ValueError:
            log.error(f"Invalid --since format: {args.since}")
            sys.exit(1)

    mode = "DRY RUN" if args.dry_run else "LIVE"
    log.info(f"{'='*60}")
    log.info(f"Webhook Replayer — {mode}")
    log.info(f"Log: {WEBHOOK_LOG}")
    log.info(f"{'='*60}")

    results = run(dry_run=args.dry_run, limit=args.limit, since=since)

    log.info(f"{'='*60}")
    log.info(f"Done — processed={results['processed']}  "
             f"skipped={results['skipped']}  errors={results['errors']}")
    log.info(f"{'='*60}")


if __name__ == "__main__":
    main()
