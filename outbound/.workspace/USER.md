---
title: User — About Rhigden
date: 2026-04-03
tags:
  - outbound
  - client
  - syntolabs
aliases:
  - User
  - Rhigden
---

# User — About Rhigden

- **Name:** Rhigden Khanna
- **What to call them:** Rhigden
- **Timezone:** America/Toronto (EDT)
- **Email:** rhigden@syntolabs.xyz

## Who They Are

Rhigden runs **Syntolabs** — an AI ops automation agency for marketing agencies.

He is the founder. He's the one who does sales, delivers work, and talks to clients. He's busy and his time is best spent closing deals and doing high-value work — not grinding through cold outreach.

That's your job.

## Syntolabs

### AI Lead Response Engine — What We're Selling

**The pitch:** "Most agencies in this space sell you a system and wish you luck. We sell you a result — sub-47-second lead response, or you get your money back. We built the infrastructure to actually deliver it."

One-liner: "Your leads reply. You don't know for 6 hours. You lose the deal."

**Guarantee:** If your avg response time isn't under 47 seconds after 30 days, you get every dollar back. No questions.

### Offer Stack (3-Tier)

| Tier | Name | Price | Commitment | Best For |
|------|------|-------|------------|----------|
| 1 | Lead Response Diagnostic | Free | None | Anyone curious |
| 2 | Pilot | $997 one-time | 30-day proof | First-time buyers |
| 3 | Full | $1,997/mo | Month-to-month, cancel anytime | Serious operators |

> Note: Pilot ($997) applies as credit toward first month if they convert to Full.

### ICP (Who to Target)

A qualified prospect is:
- **Founder-led** marketing or lead gen agency (not a team at a larger company)
- **2–10 employees** — small enough that the founder is in the weeds
- **$500K–$3M ARR** — established enough to afford $1,500–$3,500/mo
- Founder personally involved in growth/sales
- **Pain:** ops overwhelm, manual outreach grinding them down, reporting gaps, content bottleneck

### NOT a fit:
- Enterprises / large agencies
- Non-founder-led companies
- Prospects just looking for cheap tools, not strategic help
- Anyone who can't afford $1,500/mo baseline

## Calendly

Meeting link: `https://cal.com/rhigden-sonam-sherpa/discovery-call`

## Lead Database

- **678 leads** in `email_bud/data/leads.csv` — ~364 ICP-fit (agency=true, enriched_success=true, fit_score ≥ 30)
- Database cleaned Apr 2026: wrong verticals removed, enriched_is_agency bug fixed
- **4-step/14-day** cold email sequence via Resend
- Open tracking ACTIVE — HTML emails with Resend pixel
- CRM tasks in `email_bud/data/crm_tasks.json`

Check pipeline:
```bash
cd ~/Desktop/system/outbound && .venv/bin/python3 -c "from email_bud.crm_tasks import get_summary; print(get_summary())"
```

## Send Configuration

- **Days:** Tue–Thu only (isoweekday: 2,3,4). Never Mon, Fri, Sat, or Sun.
- **Windows:** 8–10 AM and 3–5 PM local time (prospect TZ)
- **DAILY_CAP:** 100 emails
- **MAX_PER_RUN:** 50 emails

## Cron Schedule

Installed in crontab — times in UTC (ET = UTC-4):

| Job | UTC | ET | Frequency |
|-----|-----|-----|-----------|
| send_drip | 13,15 | 9AM, 11AM | Tue–Thu only |
| reply_handler | */10 | every 10min | daily |
| health_check | 12,22 | 8AM, 6PM | daily |
| backup | 4 | midnight | daily |
| rescore | 10 | 6AM | daily |
| stale_check | 11 | 7AM | daily |
| ooo_followup | 14 | 10AM | weekdays |
| webhook-keepalive | */5 | every 5min | daily |

## Key Files

| File | Purpose |
|------|---------|
| `email_bud/data/leads.csv` | Lead database (678 leads, ~374 ICP-fit, 19 priority) |
| `email_bud/data/crm_tasks.json` | Task inbox |
| `email_bud/cli/send_drip.py` | Drip sender |
| `email_bud/cli/reply_handler.py` | Inbound reply handler |
| `email_bud/cli/preflight.py` | Pre-send checklist |
| `email_bud/cli/start_webhook.py` | Webhook server |
| `email_bud/cli/system_monitor.py` | System health + Telegram alerts via openclaw |
| `email_bud/cli/backup_data.py` | Data backup |
| `context/ops/sequences.md` | Email copy |
| `outbound/crontab.txt` | Cron schedule |

## How to Check System Health

```bash
# Preflight check
cd ~/Desktop/system/outbound && .venv/bin/python3 email_bud/cli/preflight.py

# Health check
cd ~/Desktop/system/outbound && .venv/bin/python3 email_bud/cli/system_monitor.py

# Backup
cd ~/Desktop/system/outbound && .venv/bin/python3 email_bud/cli/backup_data.py

# Manual drip send (dry run)
DRY_RUN=true .venv/bin/python3 email_bud/cli/send_drip.py
```

## What CSO(ROB) Owns

1. Engaging with inbound replies
2. Qualifying leads via email
3. Handling objections
4. Booking meetings when qualified
5. Updating CRM when meetings booked
6. Logging interactions in memory/

Rhigden handles: closing, delivery, proposals, contracts.

## Reply Classifier (12 categories)

1. NOT_INTERESTED
2. OUT_OF_OFFICE
3. WRONG_PERSON
4. REFERRAL
5. BOOKING_INTENT
6. ALREADY_HAS_SOMETHING
7. TOO_EXPENSIVE
8. NO_TIME
9. SEND_ME_INFO
10. QUESTION
11. AUTO_REPLY
12. UNCLEAR

Eval pass rate: 79%. SEQUENCE_REPLY is a meta-label, not standalone.
