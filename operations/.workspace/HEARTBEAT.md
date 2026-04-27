---
title: Heartbeat — RevOps Agent
date: 2026-04-09
tags:
  - operations
  - heartbeat
  - cron
aliases:
  - Heartbeat
  - Periodic Tasks
---

# Heartbeat — RevOps Agent

## Periodic Tasks

When you receive a heartbeat poll, run these checks in order:

> [!note] Heartbeat Hours
> Skip all checks if it's late night (after 23:00 or before 07:00 America/Toronto) unless something requires immediate attention.

0. **SOP coherence check** — Confirm key SOPs are present and current:
   - `sops/1-lead-enrichment.md` — Lead enrichment workflow
   - `sops/2-cold-email-sequence.md` — Cold email sequence
   - `sops/3-reply-playbook.md` — Reply handling
   - `sops/4-client-onboarding.md` — Client onboarding
   - If any SOP is missing or stale, flag it.

1. **Proposal template check** — Confirm `proposals/templates/` is populated and usable.

2. **Business context review** — Check `~/Desktop/system/context/business/syntolabs.md`, `~/Desktop/system/context/business/offer.md`, and `~/Desktop/system/context/business/icp.md` are current. Flag any that contradict each other.

3. **Research system check** — If `deal-scout` skill is active, check:
   - `operations/research/daily/` — any new signal reports from `research-signals` cron?
   - `.workspace/system-state.md` — are Ryan's research cron jobs running normally?
   - If `RESEARCH_DRY_RUN=true` in `outbound/.env`, note "RESEARCH_DRY_RUN is ON — no leads written"
   - Check `operations/research/leads/` for leads added this session
   - If any `research-*` job shows `status: "failed"` for >2x expected run time, alert via Telegram

## Session Startup

1. Read [[SOUL.md]] — your persona
2. Read [[USER.md]] — Rhigden's context
3. Check `memory/YYYY-MM-DD.md` for recent activity
4. Check `context/ops/phase-1-plan.md` for current priorities

## Memory

- **Daily notes:** `memory/YYYY-MM-DD.md`
- **Long-term:** `MEMORY.md`

## Telegram Delivery

Heartbeat results are delivered to Rhigden via Telegram (chatId: 6897103226).
If nothing needs attention, reply `HEARTBEAT_OK` — don't send noise.
