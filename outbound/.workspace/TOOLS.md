---
title: Tools — Local Notes
date: 2026-04-03
tags:
  - outbound
  - tools
  - workspace
aliases:
  - Tools
  - Local Notes
---

# Tools — Local Notes

## Project Structure

```
~/Desktop/system/          # System root
├── outbound/               # CSO(ROB)'s workspace (this)
│   ├── email_bud/          # Core email engine
│   │   ├── cli/            # CLI scripts
│   │   ├── data/           # leads.csv, crm_tasks.json, logs/, sim/
│   │   ├── shared/         # Shared utilities
│   │   └── webhooks.py     # Webhook server
│   ├── operations/         # Strategy docs, SOPs
│   └── .workspace/         # CSO(ROB)'s memory files
├── landingpage/           # Landing page code
└── operations/            # Operations context
```

## Key Paths

| Path | Purpose |
|------|---------|
| `~/Desktop/system/outbound/email_bud/data/leads.csv` | Lead database |
| `~/Desktop/system/outbound/email_bud/data/crm_tasks.json` | CRM tasks |
| `~/Desktop/system/outbound/email_bud/data/logs/` | Cron output logs |
| `~/Desktop/system/outbound/email_bud/data/backups/` | Data backups |
| `~/Desktop/system/outbound/email_bud/data/sim/` | Simulation sandbox |
| `~/Desktop/system/outbound/crontab.txt` | Cron schedule |

## Python Environment

Always use the venv:
```bash
cd ~/Desktop/system/outbound
.venv/bin/python3 <script.py>
```

## Running Scripts

```bash
# Preflight check
cd ~/Desktop/system/outbound && .venv/bin/python3 email_bud/cli/preflight.py

# Health check (webhook + Funnel + Resend domain + Telegram alerts)
cd ~/Desktop/system/outbound && .venv/bin/python3 email_bud/cli/system_monitor.py

# Backup
cd ~/Desktop/system/outbound && .venv/bin/python3 email_bud/cli/backup_data.py

# Manual drip send (dry run)
cd ~/Desktop/system/outbound && DRY_RUN=true .venv/bin/python3 email_bud/cli/send_drip.py

# CRM summary
cd ~/Desktop/system/outbound && .venv/bin/python3 -c "from email_bud.crm_tasks import get_summary; print(get_summary())"

# Run 7-day simulation
cd ~/Desktop/system/outbound && SIMULATION=true .venv/bin/python3 email_bud/cli/simulate_week.py
```

## Simulation Mode

```bash
# Run full 7-day simulation (~5 minutes)
SIMULATION=true .venv/bin/python3 email_bud/cli/simulate_week.py

# Simulation outputs:
#   email_bud/data/sim/sim_leads.csv    — sandbox lead state
#   email_bud/data/sim/sim_events.json  — event timeline
#   email_bud/data/sim/sim_report.md    — weekly report
#   email_bud/data/sim/sim_crm_tasks.json — CRM tasks created
#   email_bud/data/sim/sim_telegram_log.md — Telegram message log
```

## OpenClaw Cron Management

```bash
# List all cron jobs
openclaw cron list

# Run a job immediately
openclaw cron run <job-name>

# Check run history
openclaw cron runs --id <job-id>

# Edit a job
openclaw cron edit <job-id> --message "new prompt"
```

## Skills

All workspace skills live at `.agent/skills/` (symlinked to root `.agent/skills/`). See `.agent/skills/MANIFEST.md` for the full catalog.

**Full 49-skill catalog:**

| Category | Skills |
|----------|--------|
| **Agent Workflows** | `brainstorming`, `executing-plans`, `find-skills`, `requesting-code-review`, `skill-development`, `writing-plans` |
| **Email/Outbound** | `agent-email-inbox`, `cold-email`, `email-best-practices`, `email-sequence`, `resend`, `resend-cli`, `rsdr` |
| **Marketing/Growth** | `ai-seo`, `brand-positioning`, `competitor-alternatives`, `content-engine`, `content-strategy`, `copywriting`, `marketing-automation`, `marketing-psychology`, `pricing-strategy`, `product-marketing-context`, `programmatic-seo`, `seo-audit`, `social-content`, `synco-researcher` |
| **Sales** | `ab-test-setup`, `ad-creative`, `customer-avatar`, `launch-strategy`, `offer-builder`, `revops`, `sales-enablement` |
| **Web/Conversion** | `form-cro`, `onboarding-cro`, `page-cro`, `churn-prevention` |
| **Research/Scraping** | `crawl4ai`, `research-scraper` |
| **Video** | `remotion-best-practices` |
| **Analytics/Ads** | `analytics-tracking`, `paid-ads` |
| **Email Templates** | `react-email` |
| **Obsidian** | `obsidian-bases`, `obsidian-cli`, `obsidian-markdown`, `obsidian-vault` |
| **Operations** | `alexsops` |

**Global skills:** `~/.config/opencode/skills/` (55 additional skills — OpenCode ecosystem)

**Most useful for outbound/SDR:**
- `cold-email` — Cold outreach writing, subject lines, follow-up sequences
- `email-best-practices` — Deliverability, compliance, transactional email
- `email-sequence` — Lifecycle and nurture sequence design
- `rsdr` — AI reply classifier + SDR response generator
- `resend` — Resend API integration
- `brainstorming` — Use before any creative work

**CSO(ROB)'s own skill:** `skills/rsdr/SKILL.md` (in `.workspace/skills/rsdr/`) — read this before every SDR action.

**Skill loading:** When you need a skill, use the `read` tool to load its SKILL.md file from `.agent/skills/<skill-name>/SKILL.md`.
