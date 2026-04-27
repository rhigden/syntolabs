---
title: Outbound Email Engine
date: 2026-04-03
tags:
  - outbound
  - cold-email
  - email-automation
aliases:
  - Outbound Workspace
  - Email Engine
---

# CLAUDE.md — outbound/

Cold email sequence system. Outbound → Reply → Discovery Call Booking engine.

## What's here

- `email_bud/` — Core email automation (CLI, send, webhooks, CRM tasks)
- `docs/` — `clawtomations.md` (automation reference), `email-ops-architecture.md`

## CLI Scripts

All CLI scripts auto-enforce the venv — run them with `python3 email_bud/cli/<script>.py` from the `outbound/` directory. They will self-correct to the correct interpreter.

## Key Commands

```bash
emailbud                    # Opens TUI launcher
emailbud status             # Pipeline + funnel dashboard
emailbud leads              # Paginated lead list
emailbud lead <id>          # Inspect one lead + sequence timeline

python3 email_bud/cli/send_drip.py                      # Tue/Thu timezone-optimized drip
python3 email_bud/cli/send_drip.py --tz Europe/London  # Europe GMT/BST window
python3 email_bud/cli/reply_handler.py                  # AI reply classifier + responder (runs every 10 min)
python3 email_bud/cli/ooo_followup.py                  # OOO welcome-back follow-up
python3 email_bud/cli/stale_check.py                   # Pipeline stale deal enforcement
python3 email_bud/cli/rescore_leads.py                 # Recalculate fit + engagement scores
python3 email_bud/cli/system_monitor.py             # System health + Telegram alerts via openclaw (webhook, Funnel, Resend domain)
python3 email_bud/cli/backup_data.py                   # Backup leads.csv and CRM data (keeps last 7 daily backups)
python3 email_bud/cli/preflight.py                     # Pre-flight checks before going live
```

## CRM & Export

```bash
python3 email_bud/cli/export_crm.py                     # Full CRM export
python3 email_bud/cli/export_crm.py --filter hot        # Hot leads only
python3 email_bud/cli/export_crm.py --filter replied    # Replied leads
```

## Webhook Server

```bash
python3 email_bud/cli/start_webhook.py    # Resend + Calendly webhooks (port 5000)
FLASK_APP=email_bud/webhooks.py flask run -p 5000  # Alternative
```

## Architecture

> [!abstract] System Architecture
> Leads CSV → email_bud/data.py → email_bud/run.py (CLI) → email_bud/send.py → Resend API → Flask webhooks → back to data layer.

```
leads.csv ←→ email_bud/data.py ←→ CLI scripts (send_drip.py, reply_handler.py, etc.)
                                         ↓
                                  email_bud/send.py → Resend API
                                         ↓
                            Flask webhooks (email_bud/webhooks.py)
```

## send_drip.py — --force-send Flag

`--force-send <email>` bypasses the send window check for a specific lead while preserving all other gates (fit_score, suppression, warmup cap, enrichment). Requires `DRY_RUN=false`. Logs `WARNING [FORCE SEND] [id] email — window override in effect`. Use only for smoke tests — do not use in production cron.

## rsdr Skill & Evals

- rsdr skill: `.agent/skills/rsdr/` (AI reply classifier + SDR response generator)
- Run all evals: `python3 .agent/skills/rsdr/evals/focused_eval.py`
- Run specific harness: `python3 .agent/skills/rsdr/evals/focused_eval.py openclaw`
- Multi-harness runner: `.agent/skills/rsdr/evals/harness.py`

## OpenClaw CLI

- Use `-m` flag for message, NOT `--message` (not a valid openclaw flag)
- Gateway mode (`openclaw agent --agent outbound`) handles full 12K+ prompts
- CLI mode (`claude -p`, `opencode run`) truncates at ~7,500 chars
- JSON output: `openclaw agent --agent outbound --json`

## Active Cron Jobs (9 total)

| Job | Schedule | What |
|-----|----------|------|
| `reply-handler` | Every 10 min | Classifies replies → AI response → Calendly booking |
| `synto-heartbeat` | Weekdays 9am EDT | Morning pipeline check: OOO follow-ups, pipeline status, CRM summary |
| `send-drip` | Tue/Thu 10am EDT | Cold emails to hot leads |
| `send-drip-gmt` | Tue/Thu 8am GMT | Cold emails to Europe leads |
| `send-drip-afternoon` | Tue/Thu 3pm EDT | Afternoon EDT window |
| `ooo-followup` | Daily 5am EDT | OOO leads re-engagement |
| `webhook-replay` | Daily 2am EDT | Safety net for missed webhook events |
| `stale-check` | Daily 5am EDT | Closes dead leads, creates follow-up tasks |
| `rescore-leads` | Daily 1am EDT | Recalculates fit + engagement scores |

## Critical Rules

## Webhook Server & Auto-Funnel

`start_webhook.py` automatically starts Tailscale Funnel if not already running (auto-Funnel). Tracking pixel endpoints: `/track/open/<lead_id>` and `/track/open?e=` — both call `increment_lead_field` directly.

## Entry Gate

`enriched_success = "true"` + `fit_score >= 30` + `pipeline_stage IN ("lead", "mql", "sql")`. Empty `pipeline_stage` passes.

## MQL Write

`send_drip.py` writes `pipeline_stage="MQL"` on successful first send.

## Critical Rules

> [!warning] Critical Rules
> 1. `DRY_RUN` defaults to `True` — never change programmatically
> 2. Never mark a lead as sent before Resend confirms success
> 3. Entry gate: `enriched_success = "true"` + `fit_score >= 30` + `pipeline_stage IN ("lead", "mql", "sql")` — Pipeline Coordination Gate
> 4. Verify all webhook payloads with `RESEND_WEBHOOK_SECRET`
> 5. Every script: venv enforcement + `load_dotenv()` + `is_dry_run()` check + file logging

## Skills

All workspace skills live in `.agent/skills/` (see `.agent/skills/MANIFEST.md`).

Relevant skills for outbound:
- `cold-email` — Cold outreach writing, subject lines, follow-up sequences
- `email-best-practices` — Deliverability, compliance, transactional email
- `email-sequence` — Lifecycle and nurture sequence design
- `resend` — Resend API integration
- `rsdr` — AI reply classifier + SDR response generator

See [[clawtomations.md]] for full automation reference and [[email-ops-architecture.md]] for technical architecture details.
