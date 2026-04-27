# Synto Labs — Lean State

**Date:** 2026-04-26
**Goal:** Only what generates revenue. No expansion modules. No unused code.

---

## Outbound Engine (7 scripts, was 35)

| Script | Job | Schedule |
|--------|-----|----------|
| `send_drip.py` | Send cold emails | Tue-Thu 9am+11am ET |
| `reply_handler.py` | Handle replies | Every 10 min |
| `start_webhook.py` | Track opens/clicks | Keep alive |
| `system_monitor.py` | Health checks | Every 30 min |
| `backup_data.py` | Backup leads/CRM | Daily midnight |
| `preflight.py` | Pre-send check | Manual before sends |
| `stale_check.py` | Check stale leads | Manual as needed |

**Archived (28 scripts):**
All expansion modules (proposal machine, UGC, client reporting, content distribution), enrichment, nurture sequences, welcome sequences, audit system, simulation, metrics digest, replay webhooks, archive/export tools.

Location: `email_bud/cli/archive/`

**To restore:** `mv email_bud/cli/archive/<script>.py email_bud/cli/`

---

## Repo Structure (what's left)

```
syntolabs/
├── outbound/              # Roberto's entire job
│   ├── email_bud/
│   │   ├── cli/           # 7 core scripts
│   │   │   └── archive/   # 28 expansion scripts
│   │   ├── data/
│   │   │   ├── leads.csv
│   │   │   ├── crm_tasks.json
│   │   │   └── logs/
│   │   ├── send.py
│   │   ├── data.py
│   │   ├── templates.py
│   │   └── ...
│   ├── .env
│   ├── crontab.txt        # 5 jobs
│   └── requirements.txt   # core only
├── landingpage/           # Fletcher's job
├── growth/                # Bret's job
├── operations/            # RevOps job
├── context/               # Business docs (offer, ICP, sequences)
└── .workspace/            # Bart's job
```

---

## What Was Deleted/Moved

| Before | After |
|--------|-------|
| 35 CLI scripts | 7 core + 28 archived |
| 13 cron jobs | 5 cron jobs |
| 4 docs files (80K+) | 1 doc (email-ops-architecture.md) |
| .agentic-stack-backup (12M) | deleted |
| cloudflared.err (27M) | deleted |
| test scripts, gapfinder HTML | deleted |

---

## Size

| Area | Before | After |
|------|--------|-------|
| Full repo | 51M | ~12M |
| outbound/ | 34M | 7.5M |
| CLI scripts | 35 | 7 |

---

## Rule: No New Scripts Without This Checklist

- [ ] Does this book a meeting or send an email?
- [ ] If no → don't add it
- [ ] Can an existing script do this?
- [ ] If yes → don't add it

---

*Lean means focus. Roberto sends emails and books calls. Nothing else.*
