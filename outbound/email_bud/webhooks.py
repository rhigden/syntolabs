#!/usr/bin/env python3
"""
Webhook handler for Resend email events.

Handles:
- email.delivered: Update delivery status
- email.bounced: Mark lead as bounced, stop sequence
- email.complained: Mark lead as complained, stop sequence
- email.received: Handle replies, stop sequence
- email.suppressed: Mark lead as suppressed

Usage:
    FLASK_APP=email/webhooks.py flask run -p 5000
    ngrok http 5000
    Register webhook URL in Resend dashboard.
"""

import hashlib
import hmac
import json
import logging
import os
import re
import shutil
import tempfile
import time
from datetime import datetime
from pathlib import Path
from typing import Any

import requests
from flask import Flask, jsonify, request

from collections import defaultdict
import threading

from .data import (
    add_to_suppression_list,
    calculate_fit_score,
    calculate_engagement_score,
    get_lead_by_email,
    get_lead_by_id,
    get_mql_status,
    get_pipeline_stage,
    increment_lead_field,
    update_lead,
)
from .exceptions import EmailOpsError
from .webhook_models import ResendWebhookPayload
from .send import send_email
from .crm_tasks import create_task
from pydantic import ValidationError

_log = logging.getLogger(__name__)

RESEND_WEBHOOK_SECRET = os.getenv("RESEND_WEBHOOK_SECRET", "")
RESEND_API_KEY = os.getenv("RESEND_API_KEY", "")
CALENDLY_WEBHOOK_SECRET = os.getenv("CALENDLY_WEBHOOK_SECRET", "")
WEBHOOK_AUTH_TOKEN = os.getenv("WEBHOOK_AUTH_TOKEN", "")


def _check_auth_token() -> bool:
    if not WEBHOOK_AUTH_TOKEN:
        return True  # skip check if no token configured (backward compat)
    token = request.headers.get("Authorization", "").replace("Bearer ", "")
    return hmac.compare_digest(token, WEBHOOK_AUTH_TOKEN)


from svix import Webhook as SvixWebhook

# Lazy-loaded Svix verifier (init with secret on first call)
_svix_verifier: SvixWebhook | None = None


def _get_svix_verifier() -> SvixWebhook:
    global _svix_verifier
    if _svix_verifier is None:
        _svix_verifier = SvixWebhook(RESEND_WEBHOOK_SECRET)
    return _svix_verifier


CAL_BOOKING_URL = os.getenv(
    "CAL_BOOKING_URL", "https://cal.com/rhigden-sonam-sherpa/discovery-call"
)

# ── Webhook Redundancy Logger ──────────────────────────────────────────────────

_WEBHOOK_LOG_FILE = Path(__file__).parent / "data" / "webhook_log.jsonl"
_WEBHOOK_PROCESSED_IDS_FILE = Path(__file__).parent / "data" / "webhook_processed_ids.json"
_WEBHOOK_PROCESSED_IDS_TTL_SECONDS = 86400  # 24 hours


def _load_processed_webhook_ids() -> dict[str, float]:
    """Load the set of processed Svix event IDs with their expiry timestamps.

    Returns:
        Dict mapping event_id (str) -> expiry timestamp (float).

    Handles legacy list format (migrated to dict with timestamps in 2026-04-07).
    """
    if not _WEBHOOK_PROCESSED_IDS_FILE.exists():
        return {}
    try:
        data = json.loads(_WEBHOOK_PROCESSED_IDS_FILE.read_text())
        # Legacy list format: ["id1", "id2"] — migrate to dict with current timestamp
        if isinstance(data, list):
            now = time.time()
            return {str(id_): now for id_ in data}
        return {str(k): float(v) for k, v in data.items()}
    except (json.JSONDecodeError, OSError, ValueError):
        return {}


def _save_processed_webhook_ids(ids: dict[str, float]) -> None:
    """Save processed Svix event IDs atomically (write to temp file then rename)."""
    _WEBHOOK_PROCESSED_IDS_FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = tempfile.NamedTemporaryFile(
        mode="w", delete=False, suffix=".json", dir=_WEBHOOK_PROCESSED_IDS_FILE.parent
    )
    try:
        json.dump(ids, tmp)
        tmp.close()
        shutil.move(tmp.name, str(_WEBHOOK_PROCESSED_IDS_FILE))
    except Exception:
        try:
            tmp.close()
            Path(tmp.name).unlink(missing_ok=True)
        except OSError:
            pass


def _clean_expired_webhook_ids(ids: dict[str, float]) -> None:
    """Remove entries older than _WEBHOOK_PROCESSED_IDS_TTL_SECONDS."""
    now = time.time()
    expired = [k for k, v in ids.items() if v <= now - _WEBHOOK_PROCESSED_IDS_TTL_SECONDS]
    for k in expired:
        del ids[k]


def _is_webhook_event_processed(event_id: str) -> bool:
    """Return True if this Svix event ID has already been processed."""
    ids = _load_processed_webhook_ids()
    _clean_expired_webhook_ids(ids)
    return event_id in ids


def _mark_webhook_event_processed(event_id: str) -> None:
    """Record a Svix event ID as processed with current timestamp as expiry."""
    ids = _load_processed_webhook_ids()
    ids[event_id] = time.time()
    # Periodically clean expired entries (every ~100 writes)
    if len(ids) > 100:
        _clean_expired_webhook_ids(ids)
    _save_processed_webhook_ids(ids)


# ── Rate Limiting (per-IP, in-memory) ─────────────────────────────────────────

_rate_limit_lock = threading.Lock()
_rate_limit_counts: dict[str, list[float]] = defaultdict(list)
_RATE_LIMIT_WINDOW = 60  # seconds
_RATE_LIMIT_MAX = 100  # requests per window per IP


def _check_rate_limit(ip: str) -> bool:
    """Returns True if request is allowed, False if rate limited."""
    now = time.time()
    with _rate_limit_lock:
        _rate_limit_counts[ip] = [t for t in _rate_limit_counts[ip] if t > now - _RATE_LIMIT_WINDOW]
        if len(_rate_limit_counts[ip]) >= _RATE_LIMIT_MAX:
            return False
        _rate_limit_counts[ip].append(now)
        return True


# ── Log Rotation ──────────────────────────────────────────────────────────────


def _rotate_webhook_log_if_needed() -> None:
    """Rotate webhook_log.jsonl if it exceeds 5MB. Keeps up to 3 backups."""
    if not _WEBHOOK_LOG_FILE.exists():
        return
    try:
        if _WEBHOOK_LOG_FILE.stat().st_size > 5_000_000:  # 5MB
            # Shift existing rotated files: .3 -> delete, .2 -> .3, .1 -> .2
            for i in range(3, 0, -1):
                src = _WEBHOOK_LOG_FILE.with_suffix(f".jsonl.{i}")
                if i == 3:
                    if src.exists():
                        src.unlink()
                else:
                    dst = _WEBHOOK_LOG_FILE.with_suffix(f".jsonl.{i + 1}")
                    if src.exists():
                        src.rename(dst)
            rotated = _WEBHOOK_LOG_FILE.with_suffix(".jsonl.1")
            _WEBHOOK_LOG_FILE.rename(rotated)
            _log.info(f"Rotated webhook log to {rotated}")
    except OSError as exc:
        _log.warning(f"Webhook log rotation failed: {exc}")


def _log_webhook(event_type: str, payload: dict[str, Any], source: str = "resend") -> None:
    """Append every incoming webhook to a JSONL file for recovery if CSV updates are missed.

    Each line: {"ts": "<ISO>", "source": "resend|calendly", "type": "...", "payload": {...}}
    """
    try:
        _rotate_webhook_log_if_needed()
        _WEBHOOK_LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
        line = json.dumps(
            {
                "ts": datetime.now().isoformat(),
                "source": source,
                "type": event_type,
                "payload": payload,
            }
        )
        with open(_WEBHOOK_LOG_FILE, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception as e:
        _log.warning(f"[WEBHOOK LOG] Failed to write to JSONL: {e}")


app = Flask(__name__)

# ── Local REST API for River of Money command center ──────────────────────────
from email_bud.api import api_bp
app.register_blueprint(api_bp)

# ─── Connection Pooling ──────────────────────────────────────────────────────
_session = requests.Session()
_session.headers.update({"Authorization": f"Bearer {RESEND_API_KEY}"} if RESEND_API_KEY else {})


# ─── SCORING (imported from .data) ──────────────────────────────────────


def _fetch_email_body(event: dict[str, Any], email_id: str) -> str:
    """Fetch email body from webhook payload first, then via Resend API if needed.

    Args:
        event: Webhook event dict (checked for inline body first).
        email_id: Email ID for API fallback fetch.

    Returns:
        Email body string (plaintext preferred, HTML stripped as fallback).
    """
    # Check if body is already in the webhook payload (avoids blocking HTTP call)
    body: str = event.get("data", {}).get("body", "") or ""
    if body:
        return body

    if not RESEND_API_KEY:
        _log.warning("[WARNING] RESEND_API_KEY not set — cannot fetch email body")
        return ""

    try:
        # Use the receiving endpoint for inbound emails — /emails/receiving/{id}
        # NOT /emails/{id} which is for sent emails
        resp = _session.get(f"https://api.resend.com/emails/receiving/{email_id}", timeout=10)
        if resp.status_code == 200:
            data: Any = resp.json()
            # Prefer plaintext body, fall back to HTML stripped
            body = data.get("body", "") or ""
            if not body and data.get("html"):
                body = re.sub(r"<[^>]+>", "", data.get("html", "") or "")
            return body
        else:
            raise EmailOpsError(f"Failed to fetch email {email_id}: HTTP {resp.status_code}")
    except Exception as e:
        raise EmailOpsError(f"Failed to fetch email {email_id}: {e}") from e


def _rescore_lead(lead_id: str) -> None:
    """Recalculate scores for a lead and save."""
    lead = get_lead_by_id(lead_id)
    if not lead:
        _log.info(f"[SCORE] lead {lead_id} not found")
        return
    fit = calculate_fit_score(lead)
    eng = calculate_engagement_score(lead)
    total = fit + eng
    mql = get_mql_status(
        {**lead, "fit_score": str(fit), "engagement_score": str(eng), "total_score": str(total)}
    )
    pipeline = get_pipeline_stage(
        {**lead, "fit_score": str(fit), "engagement_score": str(eng), "total_score": str(total)}
    )
    update_lead(
        lead_id,
        fit_score=str(fit),
        engagement_score=str(eng),
        total_score=str(total),
        mql_status=mql,
        pipeline_stage=pipeline,
        updated_at=datetime.now().isoformat(),
    )
    _log.info(f"[SCORE] lead {lead_id}: fit={fit} eng={eng} total={total} [{mql}]")


def verify_signature(payload: bytes | str, headers: dict[str, str]) -> bool:
    """Verify Resend webhook signature using the official svix library.

    Args:
        payload: Raw webhook payload bytes or string (svix accepts both).
        headers: Dict with svix-id, svix-timestamp, svix-signature.

    Returns:
        True if signature is valid or verification is skipped; False otherwise.
    """
    if not RESEND_WEBHOOK_SECRET:
        _log.error("[ERROR] RESEND_WEBHOOK_SECRET not set")
        return False

    svix_id = headers.get("svix-id", "")
    svix_timestamp = headers.get("svix-timestamp", "")
    svix_signature = headers.get("svix-signature", "")

    if not all([svix_id, svix_timestamp, svix_signature]):
        _log.error("[ERROR] Missing svix headers")
        return False

    try:
        verifier = _get_svix_verifier()
        # svix library expects: verify(data: bytes|str, headers: dict[str, str])
        verifier.verify(payload, headers)
        return True
    except Exception as e:
        _log.error(f"[ERROR] Webhook signature mismatch: {e}")
        return False


def _update_lead_event(
    event: dict[str, Any],
    status: str | None,
    extra_fields: dict[str, object] | None = None,
    event_timestamp: str | None = None,
) -> int:
    """Update lead from a webhook event, then rescore.

    Args:
        event: Webhook event dict with 'data.email' key.
        status: New status string, or None to skip status update.
        extra_fields: Additional fields to update on the lead.
        event_timestamp: ISO timestamp of the event (for out-of-order protection).

    Returns:
        The lead_id of the updated lead.

    Raises:
        EmailOpsError: if lead lookup fails or id is invalid.
    """
    email = event.get("data", {}).get("email", "")
    if not email:
        raise EmailOpsError("Webhook event missing 'email' field")

    lead = get_lead_by_email(email)
    if lead is None:
        raise EmailOpsError(f"Lead not found for email: {email}")

    try:
        lead_id = int(lead["id"])
    except (ValueError, TypeError) as exc:
        raise EmailOpsError(f"Invalid lead id for {email}: {lead.get('id')}") from exc

    # Gap 9: Out-of-order protection — skip if this event is older than the last recorded event
    if event_timestamp:
        last_event_at = lead.get("last_event_at", "")
        if last_event_at and event_timestamp < last_event_at:
            _log.info(
                f"[OUT-OF-ORDER] Skipping older event on lead {lead_id} "
                f"(event_ts={event_timestamp}, last_event_at={last_event_at})"
            )
            return lead_id

    updates: dict[str, object] = {}
    if status is not None:
        updates["status"] = status
    if extra_fields:
        updates.update(extra_fields)

    # Capture counts before the update so scoring uses the original values
    open_count = lead.get("open_count", 0)
    click_count = lead.get("click_count", 0)

    fit = calculate_fit_score(lead)
    eng = calculate_engagement_score(lead)
    total = fit + eng
    mql = get_mql_status(
        {**lead, "fit_score": str(fit), "engagement_score": str(eng), "total_score": str(total)}
    )
    pipeline = get_pipeline_stage(
        {**lead, "fit_score": str(fit), "engagement_score": str(eng), "total_score": str(total)}
    )

    # Single atomic update: status/extra_fields + all scores together
    updates.update(
        fit_score=str(fit),
        engagement_score=str(eng),
        total_score=str(total),
        mql_status=mql,
        pipeline_stage=pipeline,
        updated_at=datetime.now().isoformat(),
        last_event_at=event_timestamp or datetime.now().isoformat(),
    )
    update_lead(str(lead_id), **updates)

    return lead_id


def handle_delivered(event: dict[str, Any]) -> dict[str, Any]:
    """Handle email.delivered webhook event.

    Args:
        event: Webhook payload with 'data.email' key.

    Returns:
        dict with 'status' ('processed' or 'ignored') and 'email'.

    Raises:
        EmailOpsError: never raised for delivered events (logging only).
    """
    email = event.get("data", {}).get("email", "")
    if not email:
        return {"status": "ignored", "reason": "no email"}
    _log.info(f"[DELIVERED] {email}")
    # Track delivery confirmation on the lead record
    lead = get_lead_by_email(email)
    if lead:
        update_lead(str(lead["id"]), delivered_at=datetime.now().isoformat())
    return {"status": "processed", "email": email}


def handle_bounced(event: dict[str, Any]) -> dict[str, Any]:
    """Handle email.bounced webhook event.

    Args:
        event: Webhook payload with 'data.email' key.

    Returns:
        dict with 'status', 'lead_id', and 'action' keys.

    Raises:
        EmailOpsError: if email field is missing or lead ID is invalid.
    """
    try:
        validated = ResendWebhookPayload(**event)
    except ValidationError as exc:
        raise EmailOpsError(str(exc.errors()[0]["msg"])) from exc

    event_ts = event.get("data", {}).get("created_at", "")
    lead_id = _update_lead_event(
        event, status="bounced", extra_fields={"email_sequence_step": -1}, event_timestamp=event_ts
    )
    _log.info(f"[BOUNCED] lead {lead_id} marked bounced, sequence stopped")
    return {"status": "processed", "lead_id": lead_id, "action": "stop_sequence"}


def handle_complained(event: dict[str, Any]) -> dict[str, Any]:
    """Handle email.complained webhook event.

    Args:
        event: Webhook payload with 'data.email' key.

    Returns:
        dict with 'status', 'lead_id', and 'action' keys.

    Raises:
        EmailOpsError: if email field is missing or lead ID is invalid.
    """
    try:
        validated = ResendWebhookPayload(**event)
    except ValidationError as exc:
        raise EmailOpsError(str(exc.errors()[0]["msg"])) from exc

    event_ts = event.get("data", {}).get("created_at", "")
    lead_id = _update_lead_event(
        event,
        status="complained",
        extra_fields={"email_sequence_step": -1},
        event_timestamp=event_ts,
    )
    _log.info(f"[COMPLAINED] lead {lead_id} marked complained, sequence stopped")
    return {"status": "processed", "lead_id": lead_id, "action": "stop_sequence"}


def handle_received(event: dict[str, Any]) -> dict[str, Any]:
    """Handle email.received webhook event (reply detected).

    Parses the from address, checks for unsubscribe keyword in body,
    and stops the sequence on reply or unsubscribes if needed.

    Args:
        event: Webhook payload with 'data.from' and optional 'data.email_id'.

    Returns:
        dict with 'status', 'lead_id', and 'action' ('stop_sequence' or 'unsubscribed').

    Raises:
        EmailOpsError: if lead cannot be found or updated.
    """
    try:
        validated = ResendWebhookPayload(**event)
    except ValidationError as exc:
        raise EmailOpsError(str(exc.errors()[0]["msg"])) from exc
    from_raw = validated.data.from_ or ""
    from_email = from_raw.lower()

    if not from_email:
        return {"status": "ignored", "reason": "no from email"}

    # Strip display name if present: "Name <email@x.com>" -> "email@x.com"
    if "<" in from_email:
        from_email = from_email.split("<")[-1].strip(">")

    lead = get_lead_by_email(from_email)
    if not lead:
        _log.warning(f"[REPLY] {from_email} — lead not found in CSV")
        return {"status": "ignored", "reason": "lead not found"}

    # Fetch email body via Resend API to check for unsubscribe keyword
    email_id = event.get("data", {}).get("email_id", "")
    body = ""
    if email_id:
        body = _fetch_email_body(event, email_id).lower()
    else:
        _log.warning(f"[WARNING] No email_id in received webhook — skipping body check")

    try:
        lead_id = int(lead["id"])
    except (ValueError, TypeError) as exc:
        raise EmailOpsError(f"Invalid lead id for {from_email}: {lead.get('id')}") from exc

    # Gap 9: Out-of-order protection for received events
    event_ts = event.get("data", {}).get("created_at", "") or datetime.now().isoformat()
    last_event_at = lead.get("last_event_at", "")
    if last_event_at and event_ts < last_event_at:
        _log.info(
            f"[OUT-OF-ORDER] Skipping older received event on lead {lead_id} "
            f"(event_ts={event_ts}, last_event_at={last_event_at})"
        )
        return {"status": "out_of_order", "lead_id": lead_id}

    # Detect OOO from body before overwriting status
    ooo_return_date = ""
    if body:
        body_lower = body.lower()
        if re.search(r"\b(out of office|away until|back on|returning|will be out)\b", body_lower):
            m = re.search(
                r"(?:back|return|until|returning)[:\s]+(\w+ \d+|\d+/\d+|\w+ \d+\w+)",
                body,
                re.IGNORECASE,
            )
            ooo_return_date = m.group(1) if m else ""
            _log.info(f"[OOO] Return date detected for lead {lead_id}: {ooo_return_date}")

    if "unsubscribe" in body:
        update_lead(
            str(lead_id),
            status="suppressed",
            email_sequence_step=-1,
            last_event_at=event_ts,
        )
        _rescore_lead(str(lead_id))
        _log.info(f"[UNSUBSCRIBE] {from_email} — lead {lead_id} unsubscribed via reply")
        return {"status": "processed", "lead_id": lead_id, "action": "unsubscribed"}

    # Mark as replied; OOO return date stored for follow-up scheduling
    # Store message_id for threading when AI reply is sent
    update_fields = {
        "status": "replied",
        "email_sequence_step": -1,
        "last_reply_at": datetime.now().isoformat(),
        "last_reply_email_id": email_id,
        "ooo_return_date": ooo_return_date,
        "last_event_at": event_ts,
    }
    received_msg_id = event.get("data", {}).get("message_id", "")
    if received_msg_id:
        update_fields["last_reply_message_id"] = received_msg_id

    update_lead(str(lead_id), **update_fields)
    _rescore_lead(str(lead_id))
    _log.info(f"[REPLY] {from_email} — lead {lead_id} replied, sequence stopped")
    return {"status": "processed", "lead_id": lead_id, "action": "stop_sequence"}


def handle_suppressed(event: dict[str, Any]) -> dict[str, Any]:
    """Handle email.suppressed webhook event.

    Args:
        event: Webhook payload with 'data.email' key.

    Returns:
        dict with 'status', 'lead_id', and 'action' keys.

    Raises:
        EmailOpsError: if email field is missing or lead ID is invalid.
    """
    try:
        validated = ResendWebhookPayload(**event)
    except ValidationError as exc:
        raise EmailOpsError(str(exc.errors()[0]["msg"])) from exc

    event_ts = event.get("data", {}).get("created_at", "")
    lead_id = _update_lead_event(
        event,
        status="suppressed",
        extra_fields={"email_sequence_step": -1},
        event_timestamp=event_ts,
    )
    _log.info(f"[SUPPRESSED] lead {lead_id} marked suppressed")
    return {"status": "processed", "lead_id": lead_id, "action": "stop_sequence"}


def handle_opened(event: dict[str, Any]) -> dict[str, Any]:
    """Handle email.opened webhook event.

    Uses increment_lead_field for atomic open_count increment (thread-safe).

    Args:
        event: Webhook payload with 'data.email' key.

    Returns:
        dict with 'status', 'lead_id', and 'action' keys.

    Raises:
        EmailOpsError: if email field is missing or lead ID is invalid.
    """
    try:
        validated = ResendWebhookPayload(**event)
    except ValidationError as exc:
        raise EmailOpsError(str(exc.errors()[0]["msg"])) from exc

    now = datetime.now().isoformat()
    email = event.get("data", {}).get("email", "")
    if not email:
        raise EmailOpsError("Webhook event missing 'email' field")

    lead = get_lead_by_email(email)
    if not lead:
        raise EmailOpsError(f"Lead not found for email: {email}")

    lead_id = str(lead["id"])
    event_ts = event.get("data", {}).get("created_at", "") or now

    # Atomic increment to avoid race condition with threaded Flask
    increment_lead_field(
        lead_id,
        "open_count",
        last_opened_at=now,
        first_opened_at=lead.get("first_opened_at") or now,
        last_event_at=event_ts,
    )
    _rescore_lead(lead_id)
    _log.info(f"[OPENED] lead {lead_id}")
    return {"status": "processed", "lead_id": lead_id, "action": "tracked_open"}


def handle_clicked(event: dict[str, Any]) -> dict[str, Any]:
    """Handle email.clicked webhook event.

    Uses increment_lead_field for atomic click_count increment (thread-safe).

    Args:
        event: Webhook payload with 'data.email' key.

    Returns:
        dict with 'status', 'lead_id', and 'action' keys.

    Raises:
        EmailOpsError: if email field is missing or lead ID is invalid.
    """
    try:
        validated = ResendWebhookPayload(**event)
    except ValidationError as exc:
        raise EmailOpsError(str(exc.errors()[0]["msg"])) from exc

    now = datetime.now().isoformat()
    email = event.get("data", {}).get("email", "")
    if not email:
        raise EmailOpsError("Webhook event missing 'email' field")

    lead = get_lead_by_email(email)
    if not lead:
        raise EmailOpsError(f"Lead not found for email: {email}")

    lead_id = str(lead["id"])
    event_ts = event.get("data", {}).get("created_at", "") or now

    # Atomic increment to avoid race condition with threaded Flask
    increment_lead_field(
        lead_id,
        "click_count",
        last_clicked_at=now,
        last_event_at=event_ts,
    )
    _rescore_lead(lead_id)
    _log.info(f"[CLICKED] lead {lead_id}")
    return {"status": "processed", "lead_id": lead_id, "action": "tracked_click"}


EVENT_HANDLERS = {
    "email.delivered": handle_delivered,
    "email.bounced": handle_bounced,
    "email.complained": handle_complained,
    "email.received": handle_received,
    "email.suppressed": handle_suppressed,
    "email.opened": handle_opened,
    "email.clicked": handle_clicked,
}


def _compute_hmac_sha256(secret: str, payload: str) -> str:
    """Compute HMAC-SHA256 signature in Resend/Calendly format."""
    return "sha256=" + hmac.new(secret.encode(), payload.encode(), hashlib.sha256).hexdigest()


def verify_calendly_signature(payload: str, headers: dict[str, str]) -> bool:
    """Verify Calendly webhook signature.

    Calendly webhooks do not include a timestamp in the signature header,
    so replay protection (5-minute window) is not possible with their current
    signature format. This is documented as a known limitation.

    Args:
        payload: Raw webhook payload string.
        headers: Dict with Calendly-Webhook-Signature header.

    Returns:
        True if signature is valid or verification is skipped; False otherwise.
    """
    if not CALENDLY_WEBHOOK_SECRET:
        _log.error("[ERROR] CALENDLY_WEBHOOK_SECRET not set")
        return False

    signature = headers.get("Calendly-Webhook-Signature", "")
    if not signature:
        _log.error("[ERROR] Missing Calendly webhook signature")
        return False

    expected = _compute_hmac_sha256(CALENDLY_WEBHOOK_SECRET, payload)
    if not hmac.compare_digest(expected, signature):
        _log.error("[ERROR] Calendly webhook signature mismatch")
        return False
    return True


# ── Calendly: Confirmation Email ───────────────────────────────────────────────


def _send_audit_confirmation(lead: dict[str, Any], event: dict[str, Any]) -> None:
    """Send a confirmation email immediately after a Calendly audit is booked.

    Args:
        lead: Lead dict from CSV.
        event: Calendly webhook event payload.
    """
    import resend

    resend.api_key = RESEND_API_KEY or os.getenv("RESEND_API_KEY", "")

    email = lead.get("email", "")
    first_name = (lead.get("name") or "there").split()[0]
    company = lead.get("company", "")

    # Extract booking time from Calendly payload
    payload_data = event.get("payload", {})
    invitee = payload_data.get("invitee", {})
    start_time = invitee.get("start_time", "")
    # Format: "2026-03-29T14:00:00Z" → "Monday March 29 at 2pm ET"
    booking_display = start_time
    if start_time:
        try:
            from datetime import datetime

            dt = datetime.fromisoformat(start_time.replace("Z", "+00:00"))
            booking_display = dt.strftime("%A %B %d at %-I:%M%p %Z").replace("UTC", "ET")
        except (ValueError, TypeError):
            pass

    body = f"""{first_name},

Your 30-minute ops audit is confirmed.

Date & Time: {booking_display}
Where: {CAL_BOOKING_URL}

Here's what we'll do:
- Find the one ops bottleneck costing you the most right now
- Tell you exactly what a fix looks like for {company or "your agency"}
- Give you a straight answer on whether it makes sense to do

No prep needed. Just show up with your biggest bottleneck in mind.

See you then.

Rhigden
Syntolabs"""

    try:
        send_email(
            to=email,
            subject=f"Confirmed — your Syntolabs ops audit",
            body=body,
            idempotency_key=f"audit-confirmed-{lead.get('id')}",
        )
        _log.info(f"[CALENDLY] Confirmation sent to {email}")
    except Exception as e:
        _log.warning(f"[CALENDLY] Failed to send confirmation to {email}: {e}")


@app.route("/calendly-webhook", methods=["POST"])
def calendly_webhook() -> tuple[Any, int]:
    """Handle Calendly webhook for audit booking events."""
    raw_bytes = request.get_data(cache=False)
    payload = raw_bytes.decode("utf-8")
    headers = {
        "Calendly-Webhook-Signature": request.headers.get("Calendly-Webhook-Signature", ""),
    }

    if not verify_calendly_signature(payload, headers):
        return jsonify({"error": "Invalid signature"}), 400

    try:
        event = json.loads(payload)
    except json.JSONDecodeError as e:
        _log.error(f"[ERROR] Invalid JSON: {e}")
        return jsonify({"error": "Invalid JSON"}), 400

    event_type = event.get("event", "")
    _log_webhook(event_type, event, source="calendly")
    _log.info(f"[CALENDLY] Event type: {event_type}")

    # Cal.com v2: BOOKING_CREATED | Cal.com v1 / legacy Calendly: invitee.created
    if event_type not in ("invitee.created", "BOOKING_CREATED"):
        return jsonify({"status": "ignored", "type": event_type}), 200

    payload_data = event.get("payload", {})

    # Cal.com v2: attendees is an array; legacy: invitee is an object
    attendees = payload_data.get("attendees", [])
    if attendees:
        # Cal.com v2 format — first attendee is the person who booked
        email = (attendees[0].get("email") or "").lower()
        name = attendees[0].get("name") or ""
    else:
        # Legacy Calendly format
        invitee = payload_data.get("invitee", {})
        email = (invitee.get("email") or "").lower()
        name = invitee.get("name") or ""

    if not email:
        return jsonify({"status": "ignored", "reason": "no email"}), 200

    lead = get_lead_by_email(email)
    if not lead:
        _log.warning(f"[CALENDLY] {email} — lead not found in CSV")
        return jsonify({"status": "ignored", "reason": "lead not found"}), 200

    try:
        lead_id = int(lead["id"])
    except (ValueError, TypeError) as exc:
        raise EmailOpsError(f"Invalid lead id for {email}: {lead.get('id')}") from exc
    now = datetime.now().isoformat()

    update_lead(
        str(lead_id),
        status="replied",
        audit_booked_at=now,
        pipeline_stage="SQL",
        last_stage_change_at=now,
    )
    _rescore_lead(str(lead_id))

    # Send confirmation email to lead
    _send_audit_confirmation(lead, event)

    # Create CRM task for Rhigden
    create_task(
        task_type="BOOKING_INTENT",
        lead_id=str(lead_id),
        email=email,
        name=lead.get("name", ""),
        company=lead.get("company", ""),
        note="Audit booked via Calendly — confirm pre-call brief is ready",
        extra_fields={
            "audit_booked_at": now,
            "fit_score": lead.get("fit_score", ""),
            "engagement_score": lead.get("engagement_score", ""),
        },
    )

    _log.info(f"[CALENDLY] {email} — audit booked, lead {lead_id} moved to SQL, confirmation sent")
    return jsonify({"status": "processed", "lead_id": lead_id}), 200


# ── Calendly: Cancellation ─────────────────────────────────────────────────────


@app.route("/calendly-cancel-webhook", methods=["POST"])
def calendly_cancel_webhook() -> tuple[Any, int]:
    """Handle Calendly cancellation events — mark audit as cancelled."""
    raw_bytes = request.get_data(cache=False)
    payload = raw_bytes.decode("utf-8")
    headers = {
        "Calendly-Webhook-Signature": request.headers.get("Calendly-Webhook-Signature", ""),
    }
    if not verify_calendly_signature(payload, headers):
        return jsonify({"error": "Invalid signature"}), 400
    try:
        event = json.loads(payload)
    except json.JSONDecodeError as e:
        return jsonify({"error": "Invalid JSON"}), 400

    event_type = event.get("event", "")
    # Cal.com v2: BOOKING_CANCELLED | Cal.com v1 / legacy Calendly: invitee.canceled
    if event_type not in ("invitee.canceled", "BOOKING_CANCELLED"):
        return jsonify({"status": "ignored", "type": event_type}), 200

    _log_webhook(event_type, event, source="calendly")
    payload_data = event.get("payload", {})

    # Cal.com v2: attendees is an array; legacy: invitee is an object
    attendees = payload_data.get("attendees", [])
    if attendees:
        email = (attendees[0].get("email") or "").lower()
    else:
        invitee = payload_data.get("invitee", {})
        email = (invitee.get("email") or "").lower()

    if not email:
        return jsonify({"status": "ignored", "reason": "no email"}), 200

    lead = get_lead_by_email(email)
    if not lead:
        return jsonify({"status": "ignored", "reason": "lead not found"}), 200

    try:
        lead_id = int(lead["id"])
    except (ValueError, TypeError):
        return jsonify({"error": "invalid lead id"}), 400

    now = datetime.now().isoformat()
    update_lead(
        str(lead_id),
        audit_booked_at="",  # clear the booking
        audit_cancelled_at=now,
    )
    _log.info(f"[CALENDLY CANCEL] {email} — audit cancelled, lead {lead_id}")
    return jsonify({"status": "processed", "lead_id": lead_id}), 200


# ── Post-Audit Completion Handler ─────────────────────────────────────────────
# Called when audit_completed_at is set on a lead.
# Rhigden can trigger this manually via POST /audit-completed,
# or a future Calendly "event completed" webhook will call it.


def handle_audit_completed(lead_id: str, deal_won: bool = False, audit_notes: str = "") -> None:
    """Fire post-audit emails based on deal outcome.

    Args:
        lead_id: Lead ID from CSV.
        deal_won: True if the deal closed_won, False otherwise.
        audit_notes: Free-text notes from the audit (used in recap email).
    """
    lead = get_lead_by_id(lead_id)
    if not lead:
        _log.error(f"[AUDIT COMPLETE] lead {lead_id} not found")
        return

    now = datetime.now().isoformat()

    if deal_won:
        # Move to customer
        update_lead(
            lead_id,
            status="customer",
            pipeline_stage="Closed Won",
            closed_won_at=now,
            audit_completed_at=now,
            last_stage_change_at=now,
        )
        _rescore_lead(lead_id)
        _log.info(f"[AUDIT COMPLETE] lead {lead_id} — closed_won, triggering welcome sequence")

        # Import here to avoid circular dependency
        try:
            from email_bud.cli.welcome_sequence import send_welcome_sequence

            results = send_welcome_sequence(lead)
            _log.info(f"[AUDIT COMPLETE] Welcome sequence: {results}")
        except Exception as e:
            _log.error(f"[AUDIT COMPLETE] Failed to send welcome sequence: {e}")

    else:
        # No deal — update stage to Opportunity (audit done, proposal to follow)
        update_lead(
            lead_id,
            audit_completed_at=now,
            pipeline_stage="Opportunity",
            last_stage_change_at=now,
            **({"audit_notes": audit_notes} if audit_notes else {}),
        )
        _rescore_lead(lead_id)
        _log.info(f"[AUDIT COMPLETE] lead {lead_id} — no deal, sending post-audit recap")

        try:
            from email_bud.cli.welcome_sequence import send_post_audit_recap

            results = send_post_audit_recap(lead)
            _log.info(f"[AUDIT COMPLETE] Post-audit recap: {results}")
        except Exception as e:
            _log.error(f"[AUDIT COMPLETE] Failed to send post-audit recap: {e}")


@app.route("/audit-completed", methods=["POST"])
def audit_completed_webhook() -> tuple[Any, int]:
    """Manual trigger for audit completion (Rhigden marks audit done manually).

    POST body (JSON):
        lead_id: str  (required)
        deal_won: bool (default False)
        audit_notes: str (optional, used in recap email)
    """
    if not _check_auth_token():
        return jsonify({"error": "Unauthorized"}), 401

    if request.is_json:
        data = request.json or {}
    else:
        data = request.form or {}

    lead_id = data.get("lead_id")
    if not lead_id:
        return jsonify({"error": "lead_id required"}), 400

    lead = get_lead_by_id(str(lead_id))
    if not lead:
        return jsonify({"error": "lead not found"}), 404

    deal_won = bool(data.get("deal_won", False))
    audit_notes = str(data.get("audit_notes", ""))

    handle_audit_completed(str(lead_id), deal_won=deal_won, audit_notes=audit_notes)
    return jsonify({"status": "ok", "lead_id": lead_id, "deal_won": deal_won}), 200


@app.route("/webhook", methods=["POST"])
def webhook() -> dict[str, Any]:
    """Handle incoming Resend webhooks."""
    if not _check_rate_limit(request.remote_addr):
        return jsonify({"error": "Rate limited"}), 429  # type: ignore[return-value]

    # Read raw bytes first — svix signs the exact bytes, not UTF-8 decoded text
    # Use cache=False to ensure we get the actual raw body
    raw_bytes = request.get_data(cache=False)
    payload_for_verify = raw_bytes.decode("utf-8")
    headers = {
        "svix-id": request.headers.get("svix-id", ""),
        "svix-timestamp": request.headers.get("svix-timestamp", ""),
        "svix-signature": request.headers.get("svix-signature", ""),
    }

    # Gap 1: Deduplicate retries using Svix event ID
    svix_id = headers.get("svix-id", "")
    if svix_id and _is_webhook_event_processed(svix_id):
        _log.info(f"[WEBHOOK] Duplicate Svix event {svix_id} — skipping")
        return jsonify({"status": "duplicate", "svix_id": svix_id}), 200  # type: ignore[return-value]

    if not verify_signature(raw_bytes, headers):
        return jsonify({"error": "Invalid signature"}), 400  # type: ignore[return-value]

    # Mark as processed AFTER signature verification passes
    if svix_id:
        _mark_webhook_event_processed(svix_id)

    try:
        event = json.loads(payload_for_verify)
    except json.JSONDecodeError as e:
        _log.error(f"[ERROR] Invalid JSON: {e}")
        return jsonify({"error": "Invalid JSON"}), 400  # type: ignore[return-value]

    event_type = event.get("type", "")
    _log_webhook(event_type, event, source="resend")
    handler = EVENT_HANDLERS.get(event_type)

    if not handler:
        _log.info(f"[INFO] Unhandled event type: {event_type}")
        return jsonify({"status": "ignored", "type": event_type}), 200  # type: ignore[return-value]

    # Extract for error reporting
    email = event.get("data", {}).get("email", "")
    lead_id = event.get("data", {}).get("id", "")

    try:
        result = handler(event)
        return jsonify(result), 200  # type: ignore[return-value]
    except Exception as exc:
        err_msg = f"[WEBHOOK ERROR] {event_type}: {exc}"
        if email or lead_id:
            err_msg += f" (email={email}, lead_id={lead_id})"
        _log.error(err_msg, exc_info=True)
        # Return 200 to acknowledge receipt — event was already deduped,
        # so Resend retries would be silently dropped anyway, causing permanent event loss
        return jsonify({"status": "error", "message": str(exc)}), 200  # type: ignore[return-value]


@app.route("/unsubscribe", methods=["POST"])
def handle_unsubscribe() -> tuple[Any, int]:
    """Handle List-Unsubscribe-Post clicks from mail clients (Gmail/Yahoo compliance)."""
    if not _check_rate_limit(request.remote_addr):
        return jsonify({"error": "Rate limited"}), 429
    if not _check_auth_token():
        return jsonify({"error": "Unauthorized"}), 401

    email: str | None = None
    if request.is_json:
        email = request.json.get("email") if request.json else None
    else:
        email = request.form.get("email")
    if not email:
        return jsonify({"error": "email required"}), 400

    # Persist to suppression list for CAN-SPAM compliance
    add_to_suppression_list(email)

    # Mark lead as suppressed using update_lead (avoids race conditions from manual CSV read/write)
    lead = get_lead_by_email(email)
    if lead:
        try:
            lead_id = int(lead["id"])
        except (ValueError, TypeError):
            return jsonify({"error": "invalid lead id"}), 400
        update_lead(
            str(lead_id),
            status="suppressed",
            email_sequence_step=-1,
        )
        _log.info(f"[UNSUBSCRIBE] {email} — lead {lead_id} unsubscribed via List-Unsubscribe-Post")
    return jsonify({"status": "ok"}), 200


@app.route("/health", methods=["GET"])
def health() -> dict[str, str]:
    """Health check."""
    return jsonify({"status": "ok"}), 200  # type: ignore[return-value]


# ── Tracking Pixel ─────────────────────────────────────────────────────────────
# 1x1 transparent GIF — returned when email open tracking pixel is fetched.
# Also logs the open event so we can confirm the pixel is being loaded.
_TRACKING_PIXEL = (
    b"GIF89a\x01\x00\x01\x00\x80\x00\x00\x00\x00\x00"
    b"\xff\xff\xff\x00\x00\x00\x21\xf9\x04\x01\x00\x00\x00\x00\x2c\x00\x00\x00\x00"
    b"\x01\x00\x01\x00\x00\x02\x02\x44\x01\x00\x3b"
)


@app.route("/track/open", methods=["GET"])
def track_open_email() -> tuple[Any, int]:
    """Tracking pixel for email open events (query-param based).

    Records the open directly via increment_lead_field for the matching
    lead, avoiding synthetic Resend webhook event construction.

    Query params:
        e: URL-encoded email address of the recipient.

    Returns a 1x1 transparent GIF.
    """
    email_raw = request.args.get("e", "")
    if not email_raw:
        _log.info("[TRACK] Pixel fetched with no email")
    else:
        try:
            import urllib.parse

            email = urllib.parse.unquote(email_raw)
            _log.info(f"[TRACK] Open pixel fetched for: {email}")
            lead = get_lead_by_email(email)
            if lead:
                now = datetime.now().isoformat()
                increment_lead_field(
                    str(lead["id"]),
                    "open_count",
                    last_opened_at=now,
                    first_opened_at=lead.get("first_opened_at") or now,
                )
                _rescore_lead(str(lead["id"]))
                _log.info(f"[TRACK] Recorded open for {email} (lead {lead['id']})")
            else:
                _log.warning(f"[TRACK] No lead found for email: {email}")
        except Exception as exc:
            _log.warning(f"[TRACK] Error recording open for {email_raw}: {exc}")
    headers = {
        "Content-Type": "image/gif",
        "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0",
        "Pragma": "no-cache",
        "Expires": "0",
    }
    return (_TRACKING_PIXEL, 200, headers)  # type: ignore[return-value]


@app.route("/track/open/<lead_id>", methods=["GET"])
def track_open_lead(lead_id: str) -> tuple[Any, int]:
    """Tracking pixel using lead ID directly in path.

    Records the open directly via increment_lead_field instead of
    constructing a synthetic Resend webhook event, making this path
    resilient to webhook schema changes.

    Args:
        lead_id: Integer lead ID as URL path segment.

    Returns a 1x1 transparent GIF.
    """
    _log.info(f"[TRACK] Open pixel fetched for lead_id={lead_id}")
    if lead_id:
        try:
            lead = get_lead_by_id(lead_id)
            if lead:
                now = datetime.now().isoformat()
                increment_lead_field(
                    str(lead["id"]),
                    "open_count",
                    last_opened_at=now,
                    first_opened_at=lead.get("first_opened_at") or now,
                )
                _rescore_lead(str(lead["id"]))
                _log.info(
                    f"[TRACK] Recorded open for lead {lead_id} ({lead.get('email', 'unknown')})"
                )
            else:
                _log.warning(f"[TRACK] Lead {lead_id} not found for tracking pixel")
        except Exception as exc:
            _log.warning(f"[TRACK] Error recording open for lead {lead_id}: {exc}")
    headers = {
        "Content-Type": "image/gif",
        "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0",
        "Pragma": "no-cache",
        "Expires": "0",
    }
    return (_TRACKING_PIXEL, 200, headers)  # type: ignore[return-value]


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False, threaded=True)
