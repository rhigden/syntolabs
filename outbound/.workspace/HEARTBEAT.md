---
title: Heartbeat — Periodic Tasks
date: 2026-04-07
tags:
  - outbound
  - automation
  - cron
aliases:
  - Heartbeat
  - Periodic Tasks
---

# Heartbeat — Periodic Tasks

## Periodic Tasks

When you receive a heartbeat poll, run these checks in order:

> [!note] Heartbeat Hours
> Skip all checks if it's late night (after 23:00 or before 07:00 America/Toronto) unless something requires immediate attention.

0. **Webhook health check** — Run: `curl -s https://sonams-laptop-2.tail3d276f.ts.net/health`
   - If the response is not `{"status":"ok"}`, include this WARNING in your report:
     `"⚠️ Webhook server unreachable — check Flask + Tailscale Funnel on Sonam's laptop."`
   - Or run: `python3 email_bud/cli/system_monitor.py` (checks localhost + Funnel + Resend domain)

1. **OOO Follow-up check** — Run: `cd ~/Desktop/system/outbound && .venv/bin/python3 email_bud/cli/ooo_followup.py`
   - If any OOO follow-ups were sent, report count and queue remaining.
   - If there are errors, log them but don't interrupt unless critical.

2. **Pipeline status** — Optionally check: `cd ~/Desktop/system/outbound && .venv/bin/python3 email_bud/cli/preflight.py`

3. **Health check** — `cd ~/Desktop/system/outbound && .venv/bin/python3 email_bud/cli/system_monitor.py`
   - Review any WARN or FAIL items.
   - If bounce rate >5%, open rate <30%, or reply rate <5% — flag immediately.

4. **Simulation check** — If `SIMULATION=true` is set in the environment, report simulation status instead of production checks.

## Cron Schedule (Installed)

All jobs log to `email_bud/data/logs/`. Actual schedule is in `outbound/crontab.txt`.

| Job | Schedule | Purpose |
|-----|----------|---------|
| reply-handler | */10 * * * * | Poll inbound replies (every 10 min) |
| synto-heartbeat | 0 9 * * 1-5 | Morning pipeline check (weekdays 9am ET) |
| send-drip | 0 14 * * 2,3,4 | Cold email sends (Tue-Thu, 10am ET) |
| send-drip-gmt | 0 8 * * 2,3,4 | Europe send window (Tue-Thu, 8am GMT) |
| ooo-followup | 0 9 * * * | OOO follow-ups |
| webhook-replay | 0 6 * * * | Webhook replay (safety net) |
| stale-check | 0 9 * * * | Stale lead check |
| rescore-leads | 0 5 * * * | Lead rescoring |
| backup | 0 4 * * * | Daily backup |
| system_monitor | 0 12,22 * * * | System health via openclaw (twice daily) |

## Telegram Delivery

Heartbeat results are delivered to Rhigden via Telegram (chatId: 6897103226).
If nothing needs attention, reply `HEARTBEAT_OK` — don't send noise.
