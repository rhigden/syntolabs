# Synto Labs — System Status (2026-04-26)

## ✅ What's Working

### 1. Lean Outbound Engine (7 scripts)
| Script | Status |
|--------|--------|
| `send_drip.py` | ✅ WSL2 + Win |
| `reply_handler.py` | ✅ WSL2 + Win |
| `start_webhook.py` | ✅ WSL2 + Win |
| `system_monitor.py` | ✅ WSL2 + Win |
| `backup_data.py` | ✅ WSL2 + Win |
| `preflight.py` | ✅ WSL2 + Win |
| `stale_check.py` | ✅ WSL2 + Win |

**Archived (28 scripts):** `email_bud/cli/archive/`

### 2. WSL2 — Python 3.13
```bash
wsl -d Ubuntu -e bash -c "export PATH=\$HOME/.local/bin:\$PATH && cd /mnt/c/.../outbound && uv run email_bud/cli/preflight.py"
```
Result: ✅ 678 leads, 669 sendable, DRY_RUN=true

### 3. Windows — Python 3.11 (fallback)
```bash
cd projects/syntolabs/outbound
uv run email_bud/cli/preflight.py
```
Result: ✅ Same output

### 4. Pi Subagent Extension
Location: `SecondBrain/.pi/extensions/subagent-orchestrator.ts`

**Commands:**
- `/agents` — list subagents
- `/delegate roberto preflight` — get command to run task

**Tool:** `delegate_to_agent` — LLM callable

**To activate:** Restart Pi or type `/reload`

### 5. Orchestrator Script
```bash
# WSL2
wsl -d Ubuntu -e bash -c "cd /mnt/c/.../outbound/tasks && ./orchestrate.sh roberto preflight"

# Direct
wsl -d Ubuntu ./projects/syntolabs/outbound/tasks/orchestrate.sh roberto send
```

---

## ⚠️ What's Pending

### 1. WSL2 Cron (needs systemd or manual cron service)
```bash
# Inside WSL2
sudo service cron start
crontab tasks/setup-wsl-cron.sh
```

### 2. Webhook Server ✅ (Cloudflare Worker)
- Worker script: `outbound/workers/webhook-worker.ts`
- Stores events in KV (30-day TTL)
- Python scripts read via `/events` endpoint
- No local server needed

**Deploy:**
```bash
cd outbound/workers
wrangler login
wrangler kv:namespace create "WEBHOOK_KV"
# Copy ID to wrangler.toml
wrangler deploy
```

**Set in .env:**
```env
WEBHOOK_WORKER_URL=https://syntolabs-webhooks.your-account.workers.dev
```

### 3. DRY_RUN
Still `true`. Flip to `false` when ready to send.

---

## 🎯 Next Actions

| Priority | Action | Command |
|----------|--------|---------|
| 1 | Test send in dry run | `wsl -d Ubuntu ./orchestrate.sh roberto send` |
| 2 | Start webhook | `wsl -d Ubuntu ./orchestrate.sh roberto webhook` |
| 3 | Enable Pi extension | Restart Pi or `/reload` |
| 4 | Set up WSL2 cron | `wsl -d Ubuntu bash tasks/setup-wsl-cron.sh` |
| 5 | Flip DRY_RUN | Edit `.env` → `DRY_RUN=false` |

---

## 📁 Key Files

| File | Purpose |
|------|---------|
| `outbound/LEAN.md` | What's kept vs archived |
| `outbound/WINDOWS_SETUP.md` | Windows setup guide |
| `outbound/STATUS.md` | This file |
| `outbound/tasks/orchestrate.sh` | One-shot task runner |
| `outbound/tasks/setup-wsl-cron.sh` | WSL2 cron setup |
| `outbound/workers/webhook-worker.ts` | Cloudflare webhook worker |
| `outbound/email_bud/webhook_client.py` | Python KV client |
| `.pi/extensions/subagent-orchestrator.ts` | Pi extension |
| `.env` | `DRY_RUN=true` |
| `requirements-core.txt` | Lean deps (no crawl4ai) |

---

## 🧠 How to Use Subagents

### Option A: Terminal (WSL2)
```bash
# Roberto — send emails, handle replies
wsl -d Ubuntu ./projects/syntolabs/outbound/tasks/orchestrate.sh roberto send

# Bret — write content
wsl -d Ubuntu ./projects/syntolabs/outbound/tasks/orchestrate.sh bret <task>

# Fletcher — update site
wsl -d Ubuntu ./projects/syntolabs/outbound/tasks/orchestrate.sh fletcher <task>
```

### Option B: Pi Extension (after /reload)
```
/agents                  → list agents
/delegate roberto send   → get terminal command
```

### Option C: Direct workspace
```bash
wsl -d Ubuntu -e bash -c "cd /mnt/c/.../outbound && pi"
```

---

*Last updated: 2026-04-26*
