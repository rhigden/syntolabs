---
title: Heartbeat — Root Orchestrator
date: 2026-04-09
tags:
  - orchestrator
  - heartbeat
  - cron
aliases:
  - Heartbeat
  - Periodic Tasks
---

# Heartbeat — Root Orchestrator

## Periodic Tasks

When you receive a heartbeat poll, run these checks in order:

> [!note] Heartbeat Hours
> Skip all checks if it's late night (after 23:00 or before 07:00 America/Toronto) unless something requires immediate attention.

0. **Git status check** — Run: `cd ~/Desktop/system && git status`
   - If there are uncommitted changes across workspaces, include a warning summarizing which files changed.

1. **Webhook health check** — Run: `curl -s https://sonams-laptop-2.tail3d276f.ts.net/health`
   - If the response is not `{"status":"ok"}`, include this WARNING in your report:
     `"⚠️ Webhook server unreachable — check Flask + Tailscale Funnel on Sonam's laptop."`
   - Or run: `python3 email_bud/cli/system_monitor.py` (checks localhost + Funnel + Resend domain, Telegram via openclaw)

2. **Cross-workspace coherence check** — Briefly check that key context files are present:
   - `outbound/.workspace/SOUL.md` — CSO(ROB) alive?
   - `operations/.workspace/SOUL.md` — RevOps Agent alive?
   - `growth/synco/.workspace/SOUL.md` — Content Agent alive?
   - If any are missing, flag it.

3. **Pipeline status** — Optionally delegate to CSO(ROB): `cd ~/Desktop/system/outbound && .venv/bin/python3 email_bud/cli/preflight.py`

## Cron Schedule

This orchestrator doesn't run its own cron — individual agents handle their own schedules. The orchestrator's cron role is to be the routing layer when multi-agent tasks are triggered.

## Telegram Delivery

Heartbeat results are delivered to Rhigden via Telegram (chatId: 6897103226).
If nothing needs attention, reply `HEARTBEAT_OK` — don't send noise.
