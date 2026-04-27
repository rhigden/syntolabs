---
title: Email Ops System Architecture
date: 2026-04-02
tags:
  - outbound
  - architecture
  - technical
aliases:
  - Email Ops Architecture
  - System Architecture
---

# Email Ops System Architecture

_Last updated: 2026-04-10_

## High-Level Data Flow

```mermaid
flowchart LR
    A["leads.csv<br/>(678 leads)"] --> B["data.py<br/>CSV Access Layer"]
    B --> C["email_bud/cli/<br/>CLI Scripts"]
    C --> D["Resend API"]
    D --> E["Resend<br/>Cloud Email"]
    E --> F["Webhook Server<br/>Flask :5000"]
    F --> B
```

## CLI Entry Points

The system has two modes that coexist:

**Headless (cron/CLI):** All scripts in `email_bud/cli/` are invoked by OpenClaw cron or manually.

**Interactive (TUI):** `emailbud status`, `emailbud leads`, `emailbud preview`, etc. open a full-screen terminal UI. The TUI is built with `email_bud/shell_main.py` and lives in `email_bud/shell/screens/`.

```
emailbud run <job>   # Headless: cron + manual script invocation
emailbud status      # TUI: pipeline dashboard
emailbud leads       # TUI: paginated lead browser
emailbud launch      # TUI: launcher with all options
```

```mermaid
flowchart TD
    A["openclaw cron"] --> B["emailbud run <job>"]
    B --> C{"Job name"}
    C -->|"send-drip"| D["send_drip.py<br/>Cold email sender"]
    C -->|"reply-handler"| E["reply_handler.py<br/>Inbound reply processor"]
    C -->|"health-check"| F["system_monitor.py<br/>System health monitor"]
    C -->|"preflight"| G["preflight.py<br/>Pre-send validation"]
    C -->|"start-webhook"| H["start_webhook.py<br/>Flask webhook server"]
    C -->|"ooo-followup"| I["ooo_followup.py<br/>OOO return follow-up"]
    C -->|"stale-check"| J["stale_check.py<br/>Stale lead enforcer"]
    C -->|"rescore-leads"| K["rescore_leads.py<br/>Lead scoring recalc"]
    C -->|"backup"| L["backup_data.py<br/>Data backup"]
    C -->|"replay-webhooks"| M["replay_webhooks.py<br/>Missed webhook safety net"]
    C -->|"metrics"| N["metrics.py<br/>Engagement dashboards"]
```

## Data Layer

### CSV Access Layer (`data.py`)

`data.py` is the single write/read interface for `leads.csv`. All scripts import from it.

```python
from email_bud.data import (
    get_all_leads,      # Returns list of lead dicts
    get_lead_by_id,     # Single lead lookup
    update_lead,        # Write one lead's changes to CSV
    is_lead_due,        # Is this lead ready for their next step?
    get_suppressed_emails,  # O(1) cache, 60s TTL
)
```

### Suppressed Email Cache

> [!note] Cache Optimization
> `get_suppressed_emails()` is called on every `send_email()`. To avoid O(n) CSV scan per call, a module-level cache with 60-second TTL is used.

```python
_suppressed_cache: tuple[set[str], float] | None = None  # (emails set, timestamp)

def get_suppressed_emails() -> set[str]:
    global _suppressed_cache
    now = time.time()
    if _suppressed_cache is None or (now - _suppressed_cache[1]) > 60:
        # recompute from CSV
    return _suppressed_cache[0]
```

Cache is invalidated on every `_save_csv()` call (write-through invalidation).

### CSV Write Safety

`update_lead()` uses `fcntl.flock()` around the read-modify-write cycle to prevent silent data loss from concurrent webhook handlers. `_save_csv()` uses atomic `shutil.move()` of a temp file — safe against partial writes.

### Webhook Redundancy Logger

Every incoming webhook (Resend + Calendly) is appended to `data/webhook_log.jsonl` before processing. Each line is a JSON object:

```json
{"ts": "<ISO>", "source": "resend|calendly", "type": "...", "payload": {...}}
```

This provides a recovery path if CSV updates are missed due to crashes or race conditions between webhook delivery and CSV writes.

## CSV Data Schema

Key columns in `data/leads.csv`:

| Column | Type | Description |
|--------|------|-------------|
| `id` | int | Primary key |
| `email` | string | Lead email address |
| `name` | string | Full name |
| `company` | string | Company name |
| `status` | enum | `new`, `sent`, `replied`, `suppressed`, `bounced`, `sequence_complete` |
| `email_sequence_step` | int | Current step (0–4), 0 = not started |
| `fit_score` | int | 0–100, company/role fit |
| `engagement_score` | int | 0–345, behavioral signals |
| `total_score` | int | fit + engagement |
| `mql_status` | enum | `hot`, `warm`, `cool`, `cold`, `suppress` |
| `pipeline_stage` | enum | `Lead`, `MQL`, `SQL`, `Opportunity`, `Proposal`, `Closed Won`, `Closed Lost` |
| `open_count` | int | Resend open tracking |
| `click_count` | int | Resend click tracking |
| `last_reply_at` | ISO | Last reply timestamp |
| `last_email_sent_at` | ISO | Last send timestamp |
| `resend_message_id` | string | Threading ID for current conversation |
| `enriched_is_agency` | bool | ICP fit signal |
| `enriched_success` | bool | Enrichment completed successfully |
| `ooo_return_date` | date | OOO detection return date |
| `fit_score`, `engagement_score`, `total_score` | int | Composite scores |

## Module Responsibilities

| Module | Purpose |
|--------|---------|
| `data.py` | CSV read/write, lead scoring, `get_all_leads()`, `update_lead()`, suppressed email cache |
| `templates.py` | Email copy and subject variants per step; `build_email()`, `get_subject_variant()` |
| `send.py` | Resend API wrapper with idempotency keys, retry logic, List-Unsubscribe headers |
| `webhooks.py` | Flask app handling Resend/Calendly webhooks, unsubscribe endpoint |
| `exceptions.py` | `EmailOpsError` exception type |
| `status.py` | `LeadStatus`, `MQLStatus`, `PipelineStage` StrEnums |
| `crm_tasks.py` | CRM task CRUD, `get_summary()`, `create_task()`, `update_task()` |
| `cli/send_drip.py` | Cold email sender — processes due leads, respects caps and windows |
| `cli/reply_handler.py` | Polls Resend for new replies, classifies, generates AI replies |
| `cli/preflight.py` | Pre-send validation checklist |
| `cli/system_monitor.py` | System health monitor — bounce rate, open rate, reply rate, Telegram alerts |
| `cli/backup_data.py` | Data backup to `backups/` directory |
| `cli/replay_webhooks.py` | Safety net — replays events from `webhook_log.jsonl` |
| `cli/ooo_followup.py` | OOO return follow-up scheduler |
| `cli/stale_check.py` | Closes stale leads, creates follow-up tasks |
| `cli/rescore_leads.py` | Recalculates fit + engagement scores |
| `cli/start_webhook.py` | Starts Flask webhook server on port 5000 |
| `cli/enrich_leads.py` | Batch website enrichment via crawl4ai |
| `cli/export_crm.py` | Excel-friendly CSV export |
| `cli/metrics.py` | Engagement + A/B dashboards |

## Key Constants

```python
# DRY_RUN — never disabled programmatically
is_dry_run() → os.getenv("DRY_RUN", "true").lower() == "true"

# Entry gate — leads must be enriched and promoted before Step 1
# get_due_leads() skips: status not in ("new", "sent"),
# enriched_success != "true", fit_score < 30, pipeline_stage not in ("lead","mql","sql")

# Step delays (days after previous step send — templates.py)
STEP_DELAYS = {1: 0, 2: 3, 3: 4, 4: 7}  # cumulative: 0, 3, 7, 14 days

# Lead scoring
fit_score:        0-100  (company attributes, team size, role seniority, personalization)
engagement_score: 0-345  (sequence step + opens + clicks + replies + audit booking)
total_score:      fit + engagement  (max 445)
mql_status:     hot(100+) | warm(70-99) | cool(45-69) | cold(25-44) | suppress(<25)
pipeline_stage: Lead → MQL → SQL → Opportunity → Proposal → Closed Won/Lost

# Send caps (warm-up progression)
WARMUP_WEEK1_2 = 20   # days 1-14
WARMUP_WEEK3_4 = 40   # days 15-28
WARMUP_WEEK5    = 75  # days 29-35
FULL_CAP        = 100 # day 36+
```

## Lead Scoring

### Fit Score (0–100)

| Signal | Max | Notes |
|--------|-----|-------|
| Team size 2–10 | +30 | From enrichment |
| Team size 11–25 | +20 | |
| Marketing/lead gen agency | +20 | `enriched_is_agency = "true"` |
| ICP company keywords | +15-35 | `_is_icp_company()` |
| Role seniority | +0-20 | Founder/CEO > VP > Manager |
| Personalization signal | +20 | Clay research data present |

### Engagement Score (0–345)

| Signal | Points |
|--------|--------|
| Sequence step reached | +10–30 cumulative |
| Email opened | +10–45 |
| Link clicked | +20–50 |
| Direct reply | +50 |
| Ops Audit booked | +100 (highest) |

## Email Sequence (4 Steps over 14 Days)

```mermaid
sequenceDiagram
    participant L as Lead
    participant R as Resend
    participant W as Webhook

    rect rgb(40, 50, 60)
        Note over L,R: Step 1 — Day 0 (Immediate)
        L->>R: Cold email #1 (subject A/B by lead_id % 2)
        R-->>W: delivered webhook
    end

    rect rgb(40, 50, 60)
        Note over L,R: Step 2 — Day 3 (+3 days)
        L->>R: Follow-up #2 (in_reply_to Thread-ID, subject A/B by lead_id % 2)
        R-->>W: delivered webhook
    end

    rect rgb(40, 50, 60)
        Note over L,R: Step 3 — Day 7 (+4 days)
        L->>R: Follow-up #3 (free audit offer, reply to book)
        R-->>W: delivered webhook
    end

    rect rgb(40, 50, 60)
        Note over L,R: Step 4 — Day 14 (+7 days)
        L->>R: Follow-up #4 (breakup / clean close)
        R-->>W: delivered webhook
    end
```

### Step Details

| Step | Day | Delay | Subject Variants | Angle |
|------|-----|-------|-----------------|-------|
| 1 | 0 | — | "lead follow-up", "quick question about {company}" | Cold: their ops problem |
| 2 | 3 | +3 days | "63% of leads", "response time question" | Industry data reframe |
| 3 | 7 | +4 days | "free audit", "your lead response time" | Free audit offer (reply to book) |
| 4 | 14 | +7 days | "closing the loop", "last note" | Breakup (clean close) |

**Entry gate:** Leads must have `enriched_success = "true"` before Step 1. `get_due_leads()` filters accordingly.

**Idempotency:** Each send uses key `step-{n}/lead-{id}`. Retries are safe — Resend returns the same message ID.

**Threading:** Step 2+ emails set `In-Reply-To` + `References` to the lead's last `resend_message_id`, enabling email threading.

**Personalization:** Step 1 body uses `personalization_angle` field (if present and < 200 chars, no newlines) as a hook.

## Reply & Engagement Tracking

```mermaid
sequenceDiagram
    participant R as Resend
    participant W as Flask /webhook
    participant D as data.py
    participant C as leads.csv

    R-->>W: email.received (reply from lead)
    W->>W: verify_signature() — Svix HMAC-SHA256

    alt Unsubscribe detected (body contains "unsubscribe")
        W->>D: update_lead(status="suppressed", step=-1)
        W->>D: _rescore_lead()
        Note over W,C: Lead suppressed, removed from sequence
    else OOO detected (body contains ooo keywords)
        W->>D: update_lead(status="replied", ooo_return_date=...)
        W->>D: _rescore_lead()
        Note over W,C: OOO return date stored for follow-up scheduling
    else Normal reply
        W->>D: update_lead(status="replied", step=-1, last_reply_at=now)
        W->>D: _rescore_lead()
        Note over W,C: Lead replied — sequence stops, MQL may upgrade
    end

    R-->>W: email.opened (pixel fired)
    W->>D: open_count++, first_opened_at / last_opened_at
    W->>D: _rescore_lead()

    R-->>W: email.clicked (link clicked)
    W->>D: click_count++, last_clicked_at
    W->>D: _rescore_lead()
```

### OOO Detection

On `email.received`, the webhook fetches the email body via Resend API and scans for OOO keywords:

```python
re.search(r"\b(out of office|away until|back on|returning|will be out)\b", body_lower)
```

If matched, extracts return date via regex and stores in `ooo_return_date`. The lead is marked `replied`, preserving the reply signal. `ooo_followup.py` re-engages leads after their OOO period.

### Unsubscribe Handling

Three unsubscribe paths exist:

1. **Reply unsubscribe**: Email body contains "unsubscribe" → `status="suppressed"`, step=`-1`
2. **List-Unsubscribe header click**: Mail client clicks `mailto:` link → POST to `/unsubscribe` → `status="suppressed"`, step=`-1`
3. **Resend suppression**: Resend marks address suppressed → webhook sets same

### Exit Conditions

| Event | Status | Step | Action |
|-------|--------|------|--------|
| Reply (no unsubscribe) | `replied` | `-1` | Stop sequence, rescore |
| Reply contains "unsubscribe" | `suppressed` | `-1` | Stop sequence, suppress |
| OOO reply | `replied` | `-1` | Stop sequence, store `ooo_return_date` |
| List-Unsubscribe-Post | `suppressed` | `-1` | Stop sequence, suppress |
| Bounce | `bounced` | `-1` | Stop sequence, suppress |
| Complaint | `complained` | `-1` | Stop sequence, suppress |
| Suppressed by Resend | `suppressed` | `-1` | Stop sequence |
| Calendly audit booked | `replied` | — | Move to SQL pipeline |
| Sequence completes (Step 4) | `sequence_complete` | `4` | No further auto-sends |

## Compliance & Security

### Email Compliance

> [!abstract] Compliance Summary
> All emails include List-Unsubscribe headers, physical mailing address (CAN-SPAM), and reply-to-unsubscribe in footer. GDPR/CASL: B2B outreach — legitimate interest basis.

- **List-Unsubscribe headers**: Every email includes `List-Unsubscribe` and `List-Unsubscribe-Post` headers, satisfying Gmail/Yahoo bulk sender requirements (Feb 2024 mandate)
- **Physical mailing address**: Syntolabs address in every footer (CAN-SPAM)
- **Reply-to-unsubscribe**: `reply 'unsubscribe'` in plain-text footer
- **GDPR/CASL**: B2B outreach — no consent records stored; legal basis is legitimate interest for cold email to business addresses

### Webhook Security

- **Resend Svix signature**: `svix-signature: v1,<hmac_hex>` with 5-minute replay window
- **Timestamp validation**: Rejects webhooks older than 300 seconds
- **Calendly**: HMAC-SHA256 signature (no timestamp — known limitation, replay protection not possible with current format)
- **Idempotency**: Each send uses `step-{n}/lead-{id}` — Resend deduplicates within 24-hour window

### Data Security

- **CSV injection protection**: All `csv.DictWriter` uses `quoting=csv.QUOTE_ALL` — enrichment data from scraped websites is quoted, preventing formula injection
- **File locking**: `fcntl.flock()` protects concurrent `update_lead()` calls from silent data loss
- **Structured logging**: All webhook and send operations use Python `logging` module — no `print()` to stdout

## A/B Subject Variants

Subjects are assigned deterministically by `lead_id % len(variants)`:

```python
def get_subject_variant(step: int, lead_id: int) -> str:
    for s in EMAIL_STEPS:
        if s["step"] == step:
            variants = s["subjects"]
            return variants[lead_id % len(variants)]
    return "following up"
```

This means the same lead always gets the same subject variant for a given step — no randomness, fully reproducible.

| Step | Variants | Modulo |
|------|----------|--------|
| 1 | 2 subjects | `lead_id % 2` |
| 2 | 2 subjects | `lead_id % 2` |
| 3 | 2 subjects | `lead_id % 2` |
| 4 | 2 subjects | `lead_id % 2` |

## Send Windows

| Zone | Morning | Afternoon |
|------|---------|-----------|
| ET (America/New_York) | 10am | 3–5pm |
| GMT (Europe/London) | 8am | 3–5pm |
| AEST (Australia/Sydney) | 8am | 3–5pm |

**Days:** Tue–Thu only (isoweekday 2, 3, 4). Mon, Fri, Sat, Sun sends are blocked.

Domain warm-up progression:
- Weeks 1–2: 20/day
- Weeks 3–4: 40/day
- Week 5+: 75/day
- Full: 100/day

## Performance Characteristics

| Operation | Complexity | Notes |
|-----------|-----------|-------|
| `get_all_leads()` | O(n) | Full CSV parse, no in-memory cache |
| `get_suppressed_emails()` | O(n) → O(1) after cache | 60s TTL, invalidated on write |
| `update_lead()` | O(n) | Full CSV read + write, protected by `fcntl.flock()` |
| `get_due_leads()` | O(n) | Filters: status + enrichment + step delay |
| Webhook processing | 5 CSV reads + 2 writes per event | Reduced by cache where applicable |
| Flask webhook server | Single-threaded by default | `threaded=True` enables concurrent handling |

> [!note] Scale Warning
> At 678 leads, all operations are fast. Above ~10,000 leads, CSV becomes a bottleneck — migration to SQLite is the planned path.

## Operational Files

| File | Purpose |
|------|---------|
| `email_bud/data/leads.csv` | Primary lead database (678 leads) |
| `email_bud/data/webhook_log.jsonl` | Redundancy log of all incoming webhooks |
| `email_bud/data/webhook_processed_ids.json` | Deduplication IDs for replay |
| `email_bud/data/daily_sends.json` | Daily send tracking |
| `email_bud/data/crm_tasks.json` | CRM task inbox |
| `email_bud/data/ooo_followups.json` | OOO follow-up queue |
| `email_bud/data/leads_crm_export.csv` | Excel-friendly CRM export |
| `email_bud/data/backups/` | Dated data backups |
| `email_bud/data/logs/` | Cron job output logs |
| `email_bud/data/sim/` | Simulation sandbox |
| `email_bud/data/suppression_list.json` | Global suppression list |
