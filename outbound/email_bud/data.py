import os
import csv
from email_bud.fcntl_compat import flock, LOCK_SH, LOCK_EX, LOCK_NB, LOCK_UN
import json
import logging
import re
import shutil
import tempfile
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Optional

from email_bud.exceptions import EmailOpsError

_log = logging.getLogger(__name__)
from email_bud.status import LeadStatus, PipelineStage

# ─── Suppressed Email Cache (TTL = 60s) ─────────────────────────────────────
_suppressed_cache: tuple[set[str], float] | None = None

CSV_PATH = Path(__file__).parent / "data/leads.csv"
_LEADS_LOCK_PATH = Path(__file__).parent / "data" / ".leads.lock"
if not CSV_PATH.exists():
    raise FileNotFoundError(
        f"leads.csv not found at {CSV_PATH}. Check that the data directory exists."
    )

# Canonical CSV field order (subject_variant added for A/B testing)
# NOTE: This must match the actual CSV columns exactly.
# Check email_bud/data.py:CSV_FIELDNAMES for the canonical field list.
# Fields here are written to CSV on every save; extras are silently dropped.
CSV_FIELDNAMES = [
    "id",
    "name",
    "company",
    "email",
    "status",
    "email_sequence_step",
    "fit_score",
    "engagement_score",
    "total_score",
    "mql_status",
    "pipeline_stage",
    "open_count",
    "click_count",
    "first_opened_at",
    "last_opened_at",
    "last_clicked_at",
    "last_reply_at",
    "subject_variant",
    "idempotency_key",
    "personalized",
    "enriched_name",
    "enriched_title",
    "enriched_company",
    "enriched_linkedin",
    "enriched_description",
    "enriched_services",
    "enriched_team_size",
    "enriched_is_agency",
    "enriched_website",
    "enriched_success",
    "enriched_error",
    "enriched_at",
    "audit_booked_at",
    "proposal_sent_at",
    "proposal_value",
    "closed_won_at",
    "closed_lost_at",
    "loss_reason",
    "stakeholder_count",
    "decision_timeline",
    "competitors_mentioned",
    "created_at",
    "updated_at",
    "all_resend_message_ids",
    "last_email_sent_at",
    "last_response_at",
    "awaiting_reply_from_us",
    "resend_message_id",
    "last_stage_change_at",
    "delivered_at",
    "last_event_at",
    "last_reply_message_id",
    "audit_completed_at",
    "audit_reminder_sent_at",
    "audit_brief_generated_at",
    "last_followup_sent_at",
    "followup_count",
    "nurture_sequence_sent",
    "nurture_sequence_step",
    "welcome_sequence_step",
    # Timezone / geo fields — read by send_drip.py for optimal send window detection
    "timezone",
    "location",
    # OOO and reply body fields — written by webhooks.py handle_received and reply_handler.py
    "ooo_return_date",
    "last_reply_body",
    "last_reply_email_id",
    # Personalization — set by enrich_leads.py, used in templates.py
    "personalization_angle",
    # Nurture timing — tracks when each nurture step was sent for delay gating
    "nurture_last_sent_at",
    # Deal-scout signal fields — populated by Ryan's research engine
    "signal_type",
    "signal_source",
    "signal_url",
    "signal_score",
    "data_source",
    "tech_stack",
]


def _parse_int(value: Optional[str | int | float], default: int = 0) -> int:
    """Parse a value as int, returning default on failure."""
    if value is None:
        return default
    try:
        return int(value)
    except (ValueError, TypeError):
        return default


# ─── CSV I/O ──────────────────────────────────────────────────────────────────


def _load_csv() -> list[dict[str, str]]:
    """Load leads from CSV."""
    if not CSV_PATH.exists():
        return []
    with open(CSV_PATH, "r", newline="", encoding="utf-8") as f:
        flock(f.fileno(), LOCK_SH)
        try:
            reader = csv.DictReader(f)
            return list(reader)
        finally:
            flock(f.fileno(), LOCK_UN)


_suppressed_cache_lock = threading.Lock()


def _save_csv(leads: list[dict[str, str]]) -> None:
    """Save leads to CSV atomically (write to temp file then rename).

    Note: Caller must hold .leads.lock exclusively before calling this.
    This function does NOT acquire the lock itself to avoid nested-lock deadlock.
    """
    global _suppressed_cache
    with _suppressed_cache_lock:
        _suppressed_cache = None  # invalidate cache before writing
    if not leads:
        return
    # Ensure all leads have all CSV_FIELDNAMES keys (add missing with empty string)
    for lead in leads:
        for field in CSV_FIELDNAMES:
            lead.setdefault(field, "")
    # Use canonical field order
    headers = CSV_FIELDNAMES
    tmp = tempfile.NamedTemporaryFile(mode="w", delete=False, newline="", suffix=".csv")
    try:
        with tmp:
            writer = csv.DictWriter(
                tmp, fieldnames=headers, extrasaction="ignore", quoting=csv.QUOTE_ALL
            )
            writer.writeheader()
            writer.writerows(leads)
        shutil.move(tmp.name, str(CSV_PATH))
    except Exception as exc:
        try:
            tmp.close()
            if Path(tmp.name).exists():
                Path(tmp.name).unlink()
        except OSError as e:
            _log.warning(f"Failed to clean temp file: {e}")
        raise EmailOpsError(f"Failed to write leads CSV: {exc}") from exc


# ─── Data Access ──────────────────────────────────────────────────────────────


def get_all_leads() -> list[dict[str, str]]:
    """Load all leads from the CSV file.

    Returns:
        List of lead dictionaries.

    Raises:
        EmailOpsError: if the CSV file cannot be read.
    """
    return _load_csv()


def get_lead_by_id(id: str) -> dict[str, str] | None:
    """Fetch a lead by integer ID.

    Args:
        id: Integer lead ID from CSV.

    Returns:
        Lead dictionary if found, None otherwise.

    Raises:
        EmailOpsError: if the CSV file cannot be read.
    """
    leads = _load_csv()
    for l in leads:
        if str(l.get("id")) == str(id):
            return l
    return None


def get_lead_by_email(email: str) -> dict[str, str] | None:
    """Fetch a lead by email address.

    Args:
        email: Email address to search for (case-insensitive).

    Returns:
        Lead dictionary if found, None otherwise.

    Raises:
        EmailOpsError: if the CSV file cannot be read.
    """
    leads = _load_csv()
    email_lower = email.lower()
    for l in leads:
        if (l.get("email") or "").lower() == email_lower:
            return l
    return None


def update_lead(id: str, **kwargs: Any) -> bool:
    """Update a lead by ID.

    Args:
        lead_id: Integer lead ID from CSV.
        **kwargs: CSV field names and values to update.

    Returns:
        True if lead was found and updated, False otherwise.

    Raises:
        EmailOpsError: if the CSV write fails.
        ValueError: if lead_id is not a valid integer.
    """
    lock_path = CSV_PATH.parent / ".leads.lock"
    lock_path.touch(exist_ok=True)
    lock_fd = os.open(str(lock_path), os.O_RDWR)
    acquired = False
    deadline = time.time() + 10
    try:
        while True:
            try:
                flock(lock_fd, LOCK_EX | LOCK_NB)
                acquired = True
                break
            except BlockingIOError:
                if time.time() > deadline:
                    os.close(lock_fd)
                    lock_fd = -1
                    raise RuntimeError("update_lead lock timeout after 10s")
                time.sleep(0.1)
        leads = _load_csv()
        for i, l in enumerate(leads):
            if str(l.get("id")) == str(id):
                for key, value in kwargs.items():
                    leads[i][key] = value
                leads[i]["updated_at"] = datetime.now().isoformat()
                _save_csv(leads)
                return True
        return False
    finally:
        if acquired:
            flock(lock_fd, LOCK_UN)
        if lock_fd != -1:
            os.close(lock_fd)


def promote_to_mql(id: str) -> bool:
    """Promote a lead from Lead to MQL pipeline stage.

    Called automatically by research-leads cron when enriched_success flips to
    "true" AND fit_score >= 30. Also sets last_stage_change_at.

    Args:
        id: Lead ID from CSV.

    Returns:
        True if lead was found and promoted, False otherwise.
    """
    lock_path = CSV_PATH.parent / ".leads.lock"
    lock_path.touch(exist_ok=True)
    lock_fd = os.open(str(lock_path), os.O_RDWR)
    acquired = False
    deadline = time.time() + 10
    try:
        while True:
            try:
                flock(lock_fd, LOCK_EX | LOCK_NB)
                acquired = True
                break
            except BlockingIOError:
                if time.time() > deadline:
                    os.close(lock_fd)
                    lock_fd = -1
                    raise RuntimeError("promote_to_mql lock timeout after 10s")
                time.sleep(0.1)
        leads = _load_csv()
        for i, l in enumerate(leads):
            if str(l.get("id")) == str(id):
                current_stage = l.get("pipeline_stage", "").strip().lower()
                if current_stage in (PipelineStage.MQL.value, PipelineStage.SQL.value):
                    # Already MQL or beyond — no-op
                    return True
                leads[i]["pipeline_stage"] = PipelineStage.MQL.value
                leads[i]["last_stage_change_at"] = datetime.now().isoformat()
                leads[i]["updated_at"] = datetime.now().isoformat()
                _save_csv(leads)
                _log.info(f"[PROMOTE] lead id={id} promoted to MQL")
                return True
        return False
    finally:
        if acquired:
            flock(lock_fd, LOCK_UN)
        if lock_fd != -1:
            os.close(lock_fd)


def increment_lead_field(id: str, field: str, amount: int = 1, **extra_kwargs: Any) -> bool:
    """Atomically increment a numeric field on a lead (thread-safe).

    Used for open_count and click_count to avoid race conditions
    with threaded Flask webhook processing.

    Args:
        id: Lead ID from CSV.
        field: Name of the numeric field to increment.
        amount: Increment amount (default 1).
        **extra_kwargs: Additional fields to update on the lead.

    Returns:
        True if lead was found and updated, False otherwise.
    """
    lock_path = CSV_PATH.parent / ".leads.lock"
    lock_path.touch(exist_ok=True)
    lock_fd = os.open(str(lock_path), os.O_RDWR)
    acquired = False
    deadline = time.time() + 10
    try:
        while True:
            try:
                flock(lock_fd, LOCK_EX | LOCK_NB)
                acquired = True
                break
            except BlockingIOError:
                if time.time() > deadline:
                    os.close(lock_fd)
                    lock_fd = -1
                    raise RuntimeError("increment_lead_field lock timeout after 10s")
                time.sleep(0.1)
        leads = _load_csv()
        for i, l in enumerate(leads):
            if str(l.get("id")) == str(id):
                current = int(l.get(field) or 0)
                leads[i][field] = str(current + amount)
                for key, value in extra_kwargs.items():
                    leads[i][key] = value
                leads[i]["updated_at"] = datetime.now().isoformat()
                _save_csv(leads)
                return True
        return False
    finally:
        if acquired:
            flock(lock_fd, LOCK_UN)
        if lock_fd != -1:
            os.close(lock_fd)


def add_lead(
    email: str,
    name: str = "",
    company: str = "",
    enriched_success: str = "false",
    fit_score: int = 0,
    **extra_fields: Any,
) -> dict[str, str]:
    """Add a new lead to leads.csv with status=new and email_sequence_step=0.

    Generates a new sequential integer ID. Idempotent on email — if the email
    already exists, returns the existing lead without modification.

    Args:
        email: Lead email address (required, used as dedup key).
        name: Lead full name.
        company: Lead company name.
        enriched_success: "true" if lead has been enriched — controls whether
            send_drip.py will pick this lead up (entry gate).
        fit_score: Pre-calculated fit score (0-100). If 0, send_drip.py will
            calculate it at send time via calculate_fit_score().
        **extra_fields: Any additional CSV fields to set on creation.

    Returns:
        The created (or existing) lead dict.

    Raises:
        EmailOpsError: if the CSV write fails.
        ValueError: if email is empty.
    """
    email = email.strip().lower()
    if not email:
        raise ValueError("email is required to add a lead")

    # Idempotency check: don't create duplicates
    existing = get_lead_by_email(email)
    if existing:
        _log.info(f"[ADD LEAD] {email} already exists (id={existing.get('id')}) — skipping")
        return existing

    # Acquire lock before read-modify-write to prevent concurrent data loss
    lock_path = CSV_PATH.parent / ".leads.lock"
    lock_path.touch(exist_ok=True)
    lock_fd = os.open(str(lock_path), os.O_RDWR)
    acquired = False
    deadline = time.time() + 10
    try:
        while True:
            try:
                flock(lock_fd, LOCK_EX | LOCK_NB)
                acquired = True
                break
            except BlockingIOError:
                if time.time() > deadline:
                    os.close(lock_fd)
                    lock_fd = -1
                    raise RuntimeError("add_lead lock timeout after 10s")
                time.sleep(0.1)

        leads = _load_csv()
        max_id = max(
            (int(l.get("id") or 0) for l in leads if str(l.get("id", "")).isdigit()), default=0
        )
        new_id = str(max_id + 1)

        now = datetime.now().isoformat()
        lead: dict[str, str] = {field: "" for field in CSV_FIELDNAMES}
        lead.update(
            {
                "id": new_id,
                "email": email,
                "name": name,
                "company": company,
                "status": "new",
                "email_sequence_step": "0",
                "enriched_success": enriched_success,
                "fit_score": str(fit_score),
                "engagement_score": "0",
                "total_score": str(fit_score),
                "mql_status": "cold",
                "pipeline_stage": "lead",
                "open_count": "0",
                "click_count": "0",
                "created_at": now,
                "updated_at": now,
            }
        )
        for k, v in extra_fields.items():
            if k in CSV_FIELDNAMES:
                lead[k] = str(v)

        leads.append(lead)
        _save_csv(leads)
        _log.info(f"[ADD LEAD] Created lead id={new_id} email={email} company={company}")
        return lead
    finally:
        if acquired:
            flock(lock_fd, LOCK_UN)
        if lock_fd != -1:
            os.close(lock_fd)


def get_status_counts() -> dict[str, int]:
    """Count leads by status and pipeline stage.

    Returns:
        Dictionary with counts keyed by status and pipeline stage.

    Raises:
        EmailOpsError: if the CSV file cannot be read.
    """
    leads = _load_csv()
    counts = {
        "ready": 0,
        "bounced": 0,
        "complained": 0,
        "suppressed": 0,
        "sent": 0,
        "sequence_complete": 0,
        "replied": 0,
        "lead": 0,
        "mql": 0,
        "sql": 0,
        "opp": 0,
        "proposal": 0,
        "closed_won": 0,
        "closed_lost": 0,
    }
    for lead in leads:
        status = lead.get("status", "new")
        email = lead.get("email", "")
        if not email:
            continue
        if status == LeadStatus.NEW:
            counts["ready"] += 1
            counts["lead"] += 1
        elif status == LeadStatus.BOUNCED:
            counts["bounced"] += 1
        elif status == LeadStatus.COMPLAINED:
            counts["complained"] += 1
        elif status == LeadStatus.SENT:
            counts["sent"] += 1
            stage = lead.get("pipeline_stage", PipelineStage.LEAD.value).lower()
            if stage == PipelineStage.MQL.value:
                counts["mql"] += 1
            elif stage == PipelineStage.SQL.value:
                counts["sql"] += 1
            elif stage == PipelineStage.OPPORTUNITY.value:
                counts["opp"] += 1
            elif stage == PipelineStage.PROPOSAL.value:
                counts["proposal"] += 1
        elif status == "sequence_complete":
            counts["sequence_complete"] += 1
            counts["sent"] += 1
        elif status == LeadStatus.REPLIED:
            counts["replied"] += 1
        elif status == LeadStatus.CUSTOMER:
            counts["closed_won"] += 1
        elif status == LeadStatus.CLOSED_LOST:
            counts["closed_lost"] += 1
        elif status == LeadStatus.SUPPRESSED:
            counts["suppressed"] += 1
    return counts


def get_recent_replies(hours: int = 24) -> list[dict[str, str]]:
    """Return leads with status='replied' and last_reply_at within the last N hours.

    Args:
        hours: Number of hours to look back (default 24).

    Returns:
        List of lead dictionaries with 'replied' status within the time window,
        sorted by last_reply_at descending (newest first).

    Raises:
        EmailOpsError: if the CSV file cannot be read.
    """
    leads = _load_csv()
    cutoff = datetime.now() - timedelta(hours=hours)
    replies = []
    for lead in leads:
        if lead.get("status") != "replied":
            continue
        last_reply = lead.get("last_reply_at")
        if not last_reply:
            continue
        try:
            reply_dt = datetime.fromisoformat(last_reply.replace("Z", "+00:00"))
            if reply_dt.replace(tzinfo=None) >= cutoff:
                replies.append(lead)
        except (ValueError, TypeError):
            continue
    replies.sort(key=lambda l: l.get("last_reply_at", ""), reverse=True)
    return replies


# ─── Persistent Suppression List (CAN-SPAM compliance) ──────────────────────

_SUPPRESSION_FILE = Path(__file__).parent / "data" / "suppression_list.json"


def _load_suppression_list() -> set[str]:
    """Load the persistent suppression list (survives data reloads)."""
    if not _SUPPRESSION_FILE.exists():
        return set()
    try:
        return set(json.loads(_SUPPRESSION_FILE.read_text()))
    except Exception:
        return set()


def _save_suppression_list(emails: set[str]) -> None:
    """Save the persistent suppression list."""
    _SUPPRESSION_FILE.parent.mkdir(parents=True, exist_ok=True)
    _SUPPRESSION_FILE.write_text(json.dumps(sorted(emails), indent=2))


def add_to_suppression_list(email: str) -> None:
    """Add an email to the persistent suppression list."""
    emails = _load_suppression_list()
    emails.add(email.lower().strip())
    _save_suppression_list(emails)


def remove_from_suppression_list(email: str) -> None:
    """Remove an email from the persistent suppression list."""
    emails = _load_suppression_list()
    emails.discard(email.lower().strip())
    _save_suppression_list(emails)


def get_suppressed_emails() -> set[str]:
    """Return all suppressed email addresses (cached, 60s TTL).

    Merges CSV-based suppression (status: suppressed/bounced/complained)
    with the persistent suppression list for CAN-SPAM compliance.

    Returns:
        Set of lowercase email addresses.

    Raises:
        EmailOpsError: if the CSV file cannot be read.
    """
    global _suppressed_cache
    now = time.time()
    with _suppressed_cache_lock:
        if _suppressed_cache is None or (now - _suppressed_cache[1]) > 60:
            leads = _load_csv()
            suppressed = {
                l["email"].lower()
                for l in leads
                if l.get("status") in ("suppressed", "bounced", "complained") and l.get("email")
            }
            # Merge with persistent suppression list
            suppressed |= _load_suppression_list()
            _suppressed_cache = (suppressed, now)
        return _suppressed_cache[0]


# ─── FIT SCORING ──────────────────────────────────────────────────────────────


def _infer_role(name: str) -> int:
    """Infer role seniority from name string."""
    n = name.lower()
    if any(k in n for k in ["founder", "ceo", "president", "owner", "co-founder", "cofounder"]):
        return 20
    if any(k in n for k in ["partner", "coo", "cmo", "cto", "cro"]):
        return 15
    if any(k in n for k in ["vp ", "vice president", "director", "head of", "svp", "evp"]):
        return 10
    if any(
        k in n
        for k in [
            "manager",
            "lead ",
            "strategist",
            "consultant",
            "specialist",
            "executive",
        ]
    ):
        return 0
    return 10  # Default to decision-maker for cold outreach targets


def _is_icp_company(desc: str, services: str, company: str) -> int:
    """Score how well a company matches the ICP."""
    text = f"{desc} {services} {company}".lower()
    score = 0

    # Primary ICP: marketing/lead gen agencies
    if "marketing agency" in text or "digital marketing agency" in text:
        score += 20
    elif "lead generation" in text or "demand generation" in text:
        score += 15
    elif "performance marketing" in text or "growth agency" in text:
        score += 15

    # Secondary: B2B SaaS/Tools companies (potential clients or competitors)
    icp_keywords = [
        "gtm",
        "go-to-market",
        "outbound",
        "cold email",
        "sales automation",
        "b2b",
        "saas",
        "revenue",
        "pipeline",
        "lead gen",
        " prospecting",
        "linkedin ads",
        "google ads",
        "ppc",
        "email outreach",
    ]
    matches = sum(1 for kw in icp_keywords if kw in text)
    if matches >= 2:
        score += 15
    elif matches == 1:
        score += 5

    # Company name heuristics
    if any(k in text for k in ["iq", "labs", "engine", "stack", "system", "platform", "ai"]):
        score += 5

    return min(score, 35)


def calculate_fit_score(lead: dict[str, Any]) -> int:
    """Calculate fit score per lead-scoring.md spec (max 100)."""
    score = 0

    # Company size (from enrichment — team size, or infer from description)
    team_size_str = lead.get("enriched_team_size", "0")
    try:
        team_size = int(team_size_str) if team_size_str else 0
    except ValueError:
        team_size = 0

    if team_size == 0:
        desc = lead.get("enriched_description", "").lower()
        if any(k in desc for k in ["startup", "bootstrapped", "small team", "solopreneur", "1-5"]):
            team_size = 5
        elif any(k in desc for k in ["growing", "scaling", "10+", "20+"]):
            team_size = 15

    if 2 <= team_size <= 10:
        score += 30
    elif 11 <= team_size <= 25:
        score += 20
    # <2 or >25 = 0

    # Industry (marketing agency detection)
    is_agency = lead.get("enriched_is_agency", "").lower() == "true"
    if is_agency:
        score += 20
    else:
        desc = lead.get("enriched_description", "")
        services = lead.get("enriched_services", "")
        score += _is_icp_company(desc, services, lead.get("company", ""))

    # Role (inferred from name)
    score += _infer_role(lead.get("name", ""))

    # Personalization (Clay research signal)
    if lead.get("personalized"):
        score += 20

    return min(score, 100)


# ─── ENGAGEMENT SCORING ───────────────────────────────────────────────────────


def calculate_engagement_score(lead: dict[str, Any]) -> int:
    """Calculate engagement score per lead-scoring.md spec (max 345)."""
    score = 0
    step = _parse_int(lead.get("email_sequence_step"))
    status = lead.get("status", "new")

    # Sequence progression (cumulative)
    if step >= 1:
        score += 10
    if step >= 2:
        score += 15
    if step >= 3:
        score += 20
    if step >= 4:
        score += 25
    if step >= 5:
        score += 30

    # Email opens
    opens = _parse_int(lead.get("open_count"))
    if opens >= 1:
        score += 10
    if opens >= 3:
        score += 15
    if opens >= 5:
        score += 20

    # Link clicks
    clicks = _parse_int(lead.get("click_count"))
    if clicks >= 1:
        score += 20
    if clicks >= 3:
        score += 30

    # Direct responses
    if status == "replied":
        score += 50

    # Books Ops Audit (highest intent signal)
    if lead.get("audit_booked_at"):
        score += 100

    return min(score, 345)


# ─── TOTAL SCORE & SEGMENTATION ──────────────────────────────────────────────


def calculate_total_score(lead: dict[str, Any]) -> int:
    """Total score = fit + engagement."""
    return calculate_fit_score(lead) + calculate_engagement_score(lead)


def get_mql_status(lead: dict[str, Any]) -> str:
    """MQL status per lead-scoring.md thresholds."""
    total = calculate_total_score(lead)
    replied = lead.get("status") == "replied"

    if replied or total >= 100:
        return "hot"
    elif 70 <= total <= 99:
        return "warm"
    elif 45 <= total <= 69:
        return "cool"
    elif 25 <= total <= 44:
        return "cold"
    else:
        return "suppress"


def get_pipeline_stage(lead: dict[str, Any]) -> str:
    """Pipeline stage per pipeline-stages.md."""
    status = lead.get("status", "new")
    step = _parse_int(lead.get("email_sequence_step"), 0)
    total = calculate_total_score(lead)

    if status == "customer":
        return "Closed Won"
    if status == "closed_lost":
        return "Closed Lost"
    if status == "replied" or total >= 100:
        return "SQL"
    if step > 0 or total >= 50:
        return "MQL"
    return "Lead"


# ─── DUE LEAD CHECK ─────────────────────────────────────────────────────────


def is_lead_due(lead: dict[str, Any]) -> tuple[bool, int]:
    """Check if a lead is due for their next email.

    Args:
        lead: Lead dictionary with email_sequence_step, last_email_sent_at, etc.

    Returns:
        Tuple of (is_due: bool, next_step: int). next_step is 1-4 if due, 0 if not.
    """
    from email_bud.templates import STEP_DELAYS

    now_utc = datetime.now(timezone.utc)

    try:
        step = int(lead.get("email_sequence_step") or 0)
    except (ValueError, TypeError):
        return (False, 0)

    if step == 0:
        return (True, 1)

    if step == -1:
        return (False, 0)

    last_sent = lead.get("last_email_sent_at")
    if not last_sent:
        return (False, 0)

    try:
        last_dt = datetime.fromisoformat(last_sent.replace("Z", "+00:00"))
        if last_dt.tzinfo is None:
            last_dt = last_dt.replace(tzinfo=timezone.utc)
        hours_elapsed = (now_utc - last_dt).total_seconds() / 3600
    except (ValueError, TypeError):
        return (False, 0)

    next_step = step + 1
    if next_step > 4:
        return (False, 0)

    delay_hours = STEP_DELAYS.get(next_step, 3) * 24
    return (hours_elapsed >= delay_hours, next_step)


# ─── BATCH RESCORING ─────────────────────────────────────────────────────────
