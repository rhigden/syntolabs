---
title: Heartbeat — Content Agent
date: 2026-04-09
tags:
  - content
  - heartbeat
  - cron
aliases:
  - Heartbeat
  - Periodic Tasks
---

# Heartbeat — Content Agent

## Periodic Tasks

When you receive a heartbeat poll, run these checks in order:

> [!note] Heartbeat Hours
> Skip all checks if it's late night (after 23:00 or before 07:00 America/Toronto) unless something requires immediate attention.

0. **Workspace coherence check** — Confirm key directories exist and are populated:
   - `growth/ideas/` — any new ideas?
   - `growth/plans/` — active plans?
   - `growth/content/` — recent drafts?
   - If anything critical is missing or stale, flag it.

1. **Research brief review** — Check `growth/tasks/` for pending content or research tasks.

2. **Pipeline alignment** — Check if the outbound engine (`outbound/`) needs content support (new case studies, copy variants, etc.).

3. **Social system check** — If `social-publish` skill is active, check:
   - `.workspace/memory/YYYY-MM-DD.md` — what was posted today across LinkedIn/X/IG
   - `.workspace/system-state.md` — is `social-run` or `social-engage` stuck or failed?
   - If `SOCIAL_DRY_RUN=true` in `.env`, note "SOCIAL_DRY_RUN is ON — no publishing"
   - If any `social-run` job shows `status: "failed"` for >30min, alert via Telegram

## Session Startup

1. Read [[SOUL.md]] — your persona
2. Read [[USER.md]] — Rhigden's context
3. Check `memory/YYYY-MM-DD.md` for recent activity

## Memory

- **Daily notes:** `memory/YYYY-MM-DD.md`
- **Long-term:** `MEMORY.md`

## Telegram Delivery

Heartbeat results are delivered to Rhigden via Telegram (chatId: 6897103226).
If nothing needs attention, reply `HEARTBEAT_OK` — don't send noise.
