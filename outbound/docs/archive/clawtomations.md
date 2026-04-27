---
title: Clawtomations — Syntolabs Ops Automation Reference
date: 2026-04-02
tags:
  - outbound
  - automation
  - reference
  - ops
aliases:
  - Clawtomations
  - Automation Reference
---

# Clawtomations — Syntolabs Ops Automation Reference

_Last updated: 2026-04-10_

---

## Architecture

### The Big Picture

```
SYNTO LABS OUTBOUND ENGINE

  678 LEADS (~374 ICP-fit)                    RHIGDEN'S CALENDAR
  (cold prospects)                               (meetings booked)
        ↓                                              ↑
   COLD EMAIL                                  THREADED AI
   SEQUENCES                                  REPLIES
        ↓                                              ↑
   RESEND EMAIL API  ←→  WEBHOOK SERVER  ←→  CALENDLY WEBHOOK
        ↑
   OPENCLAW (cron scheduler)  —  runs everything on a timer
        ↑
   ROB (me)  —  I handle replies, book meetings, update the CRM
```

**What each piece does:**

| Piece | What it does |
|---|---|
| **Leads database** | 678 prospects (~374 ICP-fit after entry gate — `enriched_is_agency=true` + `fit_score ≥ 30`) |
| **Cold email sender** | Sends step 1 of the sequence, then follows up automatically over 14 days |
| **Reply handler** | When someone replies, I classify it and send an AI reply in Rhigden's voice |
| **Webhook server** | Catches incoming replies and Calendly booking events — Flask on port 5000 |
| **CRM tasks** | Creates a task for Rhigden whenever a lead replies with a question or wants to book |
| **Heartbeat** | Morning check every weekday — reports pipeline status |

---

### How a Lead Moves Through the System

```
COLD LEAD ENTERS
       ↓
  QUALIFIED?
  (is it an agency? fit score ≥ 30? not already a customer? enriched_success?)
       ↓ No                    ↓ Yes
   SKIP IT              ADD TO SEQUENCE
                            ↓
                     STEP 1 EMAIL SENT
                     (14-day drip starts)
                            ↓
         REPLY? ──── No ──── WAIT ───→ NEXT STEP
              ↓ Yes
         WHAT DID THEY SAY?
              ↓
  ┌──────────┬──────────┬──────────┐
  ↓                       ↓                      ↓
WANT TO BOOK?         QUESTION?           NOT INTERESTED?
  ↓                     ↓                      ↓
BOOK MEETING         RHIGDEN GETS          CLOSE THE LEAD
ON CALENDLY          A TASK TO            (no follow-up)
+ RHIGDEN            ANSWER THE           + LOG THE REASON
GETS ALERT           QUESTION
```

---

### Reply Handler Flow

Every 10 minutes, the reply handler checks for new replies and handles them:

```
NEW REPLY DETECTED
         ↓
  MATCH TO A LEAD
         ↓
  WHAT DID THEY SAY?
         ↓
  ┌──────────────────────────────────────────────────┐
  │ BOOKING INTENT    → AI reply + Calendly link     │
  │                   → You get an urgent alert      │
  ├──────────────────────────────────────────────────┤
  │ QUESTION          → You get a task in CRM        │
  │                   → I send an AI reply           │
  ├──────────────────────────────────────────────────┤
  │ NOT INTERESTED    → Lead closed, no more emails  │
  ├──────────────────────────────────────────────────┤
  │ OUT OF OFFICE     → I note return date            │
  │                   → Follow up when they're back   │
  ├──────────────────────────────────────────────────┤
  │ AUTO REPLY        → Skip, no reply needed         │
  ├──────────────────────────────────────────────────┤
  │ WRONG PERSON      → I ask who to talk to          │
  ├──────────────────────────────────────────────────┤
  │ REFERRAL          → I thank them                  │
  │                   → Ask for colleague's email    │
  ├──────────────────────────────────────────────────┤
  │ UNCLEAR           → I send a warm check-in        │
  │                   → Ask what resonated           │
  └──────────────────────────────────────────────────┘
         ↓
  CRM UPDATED
  (everything logged)
```

### Daily Schedule

| Time (ET) | What runs |
|------|--------|
| 6am | Lead scores recalculated (`rescore-leads`) |
| 7am | Stale lead check (`stale-check`) |
| 8am | Europe send window — cold emails (`send-drip-gmt`) |
| 9am | Morning pipeline report (`synto-heartbeat`) |
| 10am | Cold emails sent US morning (`send-drip`) |
| 10am | OOO follow-ups checked (`ooo-followup`) |
| 11am | Afternoon Europe window (`send-drip-gmt`) |
| 3pm | Cold emails sent US afternoon (`send-drip-afternoon`) |
| 6pm | Evening health check (`system_monitor`) |
| Every 10 min | Reply handler checks for new replies |

*Send days are Tue–Thu only. Mon, Fri, Sat, Sun are blocked.*

---

## CRM Task Layer

Tasks are written to `email_bud/data/crm_tasks.json`. Rhigden reviews them and acts.

```
TASKS CREATED WHEN:
• Someone wants to book a call     → URGENT, 2hr SLA
• Someone asks a question          → Normal, 4hr SLA
• A booked audit reminder          → Normal, 24hr SLA
• A lead goes stale                → Normal, 24hr SLA

YOU SEE:
→ Lead name + company
→ What they said (reply excerpt)
→ Priority level
→ What to do next
```

### CRM Task Types

| Type | Priority | SLA | Created By |
|------|----------|-----|-----------|
| BOOKING_INTENT | urgent | 2hr | reply_handler, webhooks |
| QUESTION | normal | 4hr | reply_handler |
| REFERRAL | normal | 4hr | reply_handler |
| FOLLOW_UP | normal | 24hr | audit_reminder, stale_check, proposal_followup |
| FINAL_FOLLOW_UP | urgent | 24hr | stale_check |
| STALE_FOLLOW_UP | normal | 24hr | stale_check, proposal_followup |
| PIPELINE_ALERT | urgent | 4hr | client_report_monitor |
| TESTIMONIAL_REVIEW | normal | 48hr | ugc_collect |

---

## What Happens When a Reply Comes In

```
STEP 1: Reply lands — webhook fires
STEP 2: reply_handler.py polls Resend Receiving API (every 10 min)
STEP 3: I classify the reply (12-type classification)
STEP 4: AI reply generated and sent (threaded under their message)
STEP 5: CRM task created if needed
STEP 6: You get notified if it's urgent

SAFETY NET:
Missed webhooks are replayed daily at 6am by replay_webhooks.py
Nothing gets lost.
```

---

## System Status

Check system health at any time:

```bash
# Full health check
cd ~/Desktop/system/outbound && .venv/bin/python3 email_bud/cli/system_monitor.py

# CRM task summary
cd ~/Desktop/system/outbound && .venv/bin/python3 -c "from email_bud.crm_tasks import get_summary; print(get_summary())"

# Preflight (pre-send validation)
cd ~/Desktop/system/outbound && .venv/bin/python3 email_bud/cli/preflight.py

# Webhook health
curl https://sonams-laptop-2.tail3d276f.ts.net/health
```

---

## TODOs

| # | Idea | Owner | Status |
|---|------|-------|--------|
| 1–3 | **Reply Archive / Fallback Agent / Intent Sequencer** — built | Roberto | ✅ Done |
| 4 | **25th Hour** — LP variant only, don't rebrand | Rhigden | ⏳ Pending |
| 5 | **Inverse Newsletter** — warm list first, Rhigden writes voice | Rhigden | ⏳ Pending |
| 6 | **Fallback Agent hold-for-review** — review in 4 weeks | Roberto | ⏳ Pending |

---

## OpenClaw Agents

| Agent | Purpose |
|-------|---------|
| `outbound` (🤖 Roberto) | Primary SDR agent — `~/Desktop/system/outbound/.workspace`. Routes: Telegram DMs, webchat |
| `main` | Default agent — `~/.openclaw/workspace`. General purpose |
| Sub-agents | Ephemeral one-shots for reply generation, fallback classification, etc. |

**Telegram:** Connected to Roberto via bot `@Syntolabs_Bot`. DM it to reach Roberto on mobile.

---

## Active Cron Jobs

Managed via `openclaw cron list` / `cron run <id>` / `cron remove <id>`.

| Job | Schedule (ET) | Command | Notes |
|-----|----------|---------|-------|
| `send-drip` | Tue–Thu 10am | `emailbud run send-drip` | US morning send |
| `send-drip-gmt` | Tue–Thu 8am GMT | `emailbud run send-drip --tz Europe/London` | Europe morning |
| `send-drip-afternoon` | Tue–Thu 3pm | `emailbud run send-drip` | US afternoon |
| `reply-handler` | Every 10 min | `emailbud run reply-handler` | Classifies replies, sends AI replies |
| `synto-heartbeat` | Weekdays 9am | `emailbud run heartbeat` | Morning pipeline check |
| `system_monitor` | 8am + 6pm | `emailbud run system_monitor` | System health monitor |
| `ooo-followup` | Weekdays 10am | `emailbud run ooo-followup` | OOO return follow-up |
| `stale-check` | Weekdays 7am | `emailbud run stale-check` | Closes stale leads |
| `rescore-leads` | Daily 6am | `emailbud run rescore-leads` | Recalculates scores |
| `backup` | Daily midnight | `emailbud run backup` | Data backup |
| `webhook-replay` | Daily 6am | `emailbud run replay-webhooks` | Missed webhook safety net |

**11 active jobs.**

---

## Script Inventory

### Outbound Engine

| Script | Trigger | What |
|--------|---------|------|
| `email_bud/cli/send_drip.py` | Cron | Sends next sequence step to due leads. Gates: `enriched_success=true` + `fit_score ≥ 30` + `pipeline_stage IN ("lead","mql","sql")`. Sorted by fit desc. Caps: 20→40→75→100/day. |
| `email_bud/cli/reply_handler.py` | Cron (10min) | Detects replies → 12-type classification → AI reply → CRM task. Paginated. |
| `email_bud/cli/preflight.py` | Manual / pre-send | Pre-send validation checklist. Checks: API keys, data, send gates, templates, infrastructure. |
| `email_bud/cli/system_monitor.py` | Cron (twice daily) | Bounce rate, open rate, reply rate, Telegram alerts, webhook/Funnel/Resend domain health. |
| `email_bud/cli/ooo_followup.py` | Cron (weekdays) | Sends welcome-back email 1 day after OOO return date. |
| `email_bud/cli/stale_check.py` | Cron (weekdays) | Closes dead leads, creates follow-up tasks. |
| `email_bud/cli/rescore_leads.py` | Cron (daily) | Recalculates fit + engagement scores. |
| `email_bud/cli/backup_data.py` | Cron (daily) | Backs up leads.csv, crm_tasks.json, suppression_list.json. |
| `email_bud/cli/replay_webhooks.py` | Cron (daily) | Safety net — replays events from webhook_log.jsonl. |
| `email_bud/cli/start_webhook.py` | Manual | Starts Flask webhook server on port 5000. Must be running for Resend + Calendly webhooks. |
| `email_bud/cli/enrich_leads.py` | Manual | Batch enrichment via crawl4ai. |
| `email_bud/cli/enrich_timezones.py` | Manual | Geo-segment leads by timezone. |
| `email_bud/cli/export_crm.py` | Manual | Excel-friendly CSV export. |
| `email_bud/cli/metrics.py` | Manual | Engagement + A/B dashboards. |
| `email_bud/cli/simulate_week.py` | Manual | 7-day compressed simulation in sandbox. |

### Proposal Machine

| Script | Trigger | What |
|--------|---------|------|
| `email_bud/cli/proposal_machine.py` | Manual | Unified CLI: `assess`, `extract`, `build`, `generate`, `send`, `full` subcommands |
| `email_bud/cli/proposal_followup.py` | Cron | 3-touch post-proposal cadence (Day 2/5/10) |

### UGC + Social Proof

| Script | Trigger | What |
|--------|---------|------|
| `email_bud/cli/ugc_milestone_check.py` | Cron (Sat) + manual | Lists active clients without testimonials |
| `email_bud/cli/ugc_collect.py` | Cron (daily) | Formats reply → testimonial in proof library |
| `email_bud/cli/ugc_publish.py` | Manual | Generates 10-format content pack |

### Client Reporting

| Script | Trigger | What |
|--------|---------|------|
| `email_bud/cli/client_report_delivery.py` | Per-client or `--all` | Fetches + renders + sends reports |
| `email_bud/cli/client_reporting_setup.py` | Per-client | 4-step onboarding wizard |
| `email_bud/cli/client_report_monitor.py` | Cron (Wed) | Health-checks all client configs |

### Content Distribution

| Script | Trigger | What |
|--------|---------|------|
| `email_bud/cli/content_distribution.py` | Manual | Blog/testimonial/case study → 10 formats + calendar |

### Cross-System

| Script | Trigger | What |
|--------|---------|------|
| `email_bud/cli/audit_reminder.py` | Cron (hourly) | 24h reminder before booked audits → creates FOLLOW_UP task |
| `email_bud/cli/generate_audit_brief.py` | Pre-call | Generates pre-call brief from lead data + sequence history |
| `email_bud/cli/reply_archive.py` | Cron (Mon) | Weekly Reply Intelligence Digest |
| `email_bud/cli/intent_signal.py` | Cron (Mon) | Indeed scrape → advances matched leads to step 2 |
| `email_bud/cli/send_metrics_digest.py` | Cron (Sat) | Weekly executive digest to Rhigden |
| `email_bud/cli/welcome_sequence.py` | Manual | Post-close 3-email onboarding |
| `email_bud/cli/run_synco_research.py` | Manual | Orchestrates synco research pipeline |

---

## Reply Classification Decision Tree

```
Reply → OOO keywords?        → OUT_OF_OFFICE → schedule follow-up
     → Unsubscribe header?   → SUPPRESSED, no reply
     → Negative keywords?    → NOT_INTERESTED → closed_lost + loss_reason
     → Booking keywords?     → BOOKING_INTENT → AI reply (Calendly in body) + CRM task
     → Referral keywords?    → REFERRAL → extract colleague + FOLLOW_UP
     → Wrong person?         → WRONG_PERSON → ask for redirect
     → Auto-reply pattern?   → AUTO_REPLY → skip
     → Default               → UNCLEAR → AI reply + CRM task
```

---

## Threading Architecture

All outbound emails threaded via custom SMTP `Message-ID` header:
- **Custom Message-ID** set on every outbound email: `<uuid@syntolabs.xyz>` for replies, `<drip-{lead_id}-{step}@syntolabs.xyz>` for drip sequences
- **In-Reply-To**: the lead's received `message_id` (from Resend Receiving API)
- **References**: our custom Message-ID + their Message-ID (full chain for Gmail threading)
- **Subject**: `Re: ` prefix stripped to avoid "Re: Re: ..."
- Stored on lead as `resend_message_id` + `all_resend_message_ids[]`
- NOT the Resend internal `email_id` — that doesn't work for threading

---

## Webhook Redundancy

```
Resend/Calendly → Flask (:5000) → validate → log to webhook_log.jsonl → update_lead()
                                                        ↓ miss?
                           emailbud run replay-webhooks (daily 6am) ← read log → apply
```

Webhook server: `python3 email_bud/cli/start_webhook.py`
External URL: `https://sonams-laptop-2.tail3d276f.ts.net`

---

## Conventions

> [!warning] Core Conventions
> - **DRY_RUN defaults to True** — flip with `DRY_RUN=false` in `.env`
> - **All cron jobs use `emailbud run <job>`** — OpenClaw never needs internal file paths
> - **Entry gate:** `enriched_success = "true"` + `fit_score >= 30` + `pipeline_stage IN ("lead","mql","sql")` — Pipeline Coordination Gate prevents Rob from outreaching leads Ryan just discovered but hasn't promoted yet
> - **Webhook server must be running** for Calendly + Resend events: `python3 email_bud/cli/start_webhook.py`
> - **All scripts** auto-inherit the venv at `.venv/bin/python3`
> - **CRM tasks + leads CSV** use `fcntl.flock(LOCK_EX)` — safe for concurrent writes

---

## Critical Fixes Applied (2026-04-10)

> [!tip] This Update
> Docs brought in sync with current state: TUIShell removed, CLI scripts confirmed as canonical, lead count corrected to 678, all script paths updated, cron schedule corrected.

### 2026-04-01 / 2026-04-02

- CRM tasks: `fcntl.flock(LOCK_EX)` on read/write — no silent data loss
- Webhook: single `update_lead()` call — no race window
- Reply handler: paginated API polling — all emails processed
- Send counter: atomic temp-file rename under LOCK_EX — crash-safe
- Reply log: 5MB rotation to `.log.1` — no unbounded growth
- Webhook events: Svix ID dedup with 1hr TTL — no double-processing
- Out-of-order: `last_event_at` timestamp check — delivered/bounced race eliminated
- Email threading: Custom `Message-ID` header — proper Gmail conversation threading
- BOOKING_INTENT shortcut removed — all replies go through AI reply generator
- `ok`/`okay` removed from AUTO_REPLY patterns — short human acknowledgments get AI reply
- Reply handler polling: now every 10 min
- AI reply prompt: moved to editable `sdr-prompt.md`
- Heartbeat cron: weekday 9am EDT morning pipeline check

### 2026-04-07

- Webhook server path fixed: was running from wrong directory
- All scripts confirmed live — DRY_RUN=false
