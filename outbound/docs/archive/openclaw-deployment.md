# OpenClaw Deployment Documentation

**Project:** Syntolabs Outbound Engine  
**Last Updated:** 2026-04-09  
**OpenClaw Version:** latest (npm package)

---

## Architecture Overview

```
OPENCLAW AGENT (Roberto/CSO)
│
├── Workspace: ~/.openclaw/workspace/  (default agent)
│   └── OR: ~/Desktop/system/outbound/.workspace/  (outbound agent)
│
├── Cron Scheduler  ─────────────────────────────────────────────────
│   └── openclaw cron  →  emailbud run <job-name>  →  Python CLI scripts
│
├── Reply Handler Chain  ────────────────────────────────────────────
│   reply_handler.py  →  OpenClaw sub-agent  →  AI reply generation
│                          │                    │
│                          │                    └── Falls back to build_reply() template
│                          └── fallback_classify()  →  system agent (2nd opinion)
│
└── Evals Harness  ─────────────────────────────────────────────────
    └── openclaw eval --harness  →  rsdr skill evals
```

### What Calls What

| Component | Calls | Via |
|-----------|-------|-----|
| OpenClaw cron | `emailbud run <job>` | `run.py` dispatcher |
| reply_handler.py | OpenClaw agent | `subprocess.run()` to `/opt/homebrew/bin/openclaw` |
| Evals | OpenClaw eval | `openclaw eval --harness <path>` |
| OpenClaw agent | Skill files | Loaded from `.workspace/skills/` |

---

## 1. Installation Requirements

### OpenClaw CLI

```bash
# Install via npm (requires Node.js)
npm install -g openclaw

# Verify installation
openclaw --version

# Confirm binary location
which openclaw
# → /opt/homebrew/bin/openclaw (macOS Homebrew)
# → /usr/local/bin/openclaw (Linux)
```

**Critical Path:** The OpenClaw binary is located at `/opt/homebrew/bin/openclaw` (symlink to `../lib/node_modules/openclaw/openclaw.mjs`).

### Python Environment

```bash
cd ~/Desktop/system/outbound
.venv/bin/python3 --version  # Should be Python 3.11+
```

All CLI scripts auto-enforce the venv at `.venv/bin/python3`. Do not activate manually.

### Environment Variables

```bash
# Required in outbound/.env
RESEND_API_KEY=re_xxxxx
DRY_RUN=false                    # false = live sends enabled
ALERT_EMAIL=rhigden@syntolabs.xyz
CAL_BOOKING_URL=https://cal.com/rhigden-sonam-sherpa/discovery-call

# Optional
RSDR_PREFLIGHT=true             # Enable preflight evals on startup
SIMULATION=true                 # Sandbox mode (no real emails)
```

### Install Cron Jobs

```bash
crontab ~/Desktop/system/outbound/crontab.txt

# Verify
crontab -l
```

---

## 2. The Hardcoded Path Issue

### Current State

The OpenClaw CLI path is **hardcoded** in multiple files:

| File | Line | Path |
|------|------|------|
| `reply_handler.py` | 473 | `/opt/homebrew/bin/openclaw` |
| `harness.py` | 156 | `/opt/homebrew/bin/openclaw` |
| `run_evals.py` | 73 | `/opt/homebrew/bin/openclaw` |
| `agent.py` | 131 | `/opt/homebrew/bin/openclaw` |
| `real_reply_test.py` | 54 | `/opt/homebrew/bin/openclaw` |

### Why This Is a Problem

- **macOS Homebrew**: Installs to `/opt/homebrew/bin/openclaw`
- **Linux**: Typically `/usr/local/bin/openclaw` or `~/.local/bin/openclaw`
- **npm global**: `npm install -g openclaw` uses npm's prefix (varies by OS/config)

Deploying to a new client machine with a different OS or Node.js setup will fail with:
```
FileNotFoundError: [Errno 2] No such file or directory: '/opt/homebrew/bin/openclaw'
```

### How to Make It Portable

**Option A: Use `which` at runtime (recommended)**

Replace hardcoded paths with a runtime lookup:

```python
import shutil

def _get_openclaw_path() -> str:
    """Resolve OpenClaw CLI path dynamically."""
    path = shutil.which("openclaw")
    if path:
        return path
    # Fallback for Homebrew on macOS
    homebrew_path = Path("/opt/homebrew/bin/openclaw")
    if homebrew_path.exists():
        return str(homebrew_path)
    local_path = Path.home() / ".local" / "bin" / "openclaw"
    if local_path.exists():
        return str(local_path)
    raise FileNotFoundError("openclaw not found in PATH or standard locations")

# Usage in _call_openclaw_agent():
OPENCLAW_BIN = _get_openclaw_path()
result = subprocess.run(
    [OPENCLAW_BIN, "agent", "--agent", "outbound", "--message", prompt, "--thinking", "off"],
    ...
)
```

**Option B: Environment variable**

```python
OPENCLAW_BIN = os.getenv("OPENCLAW_BIN", "/opt/homebrew/bin/openclaw")
```

**Option C: Config file**

```json
// ~/.openclaw/openclaw.json
{
  "cli_path": "/usr/local/bin/openclaw"
}
```

### Portability Checklist for New Deployments

- [ ] Run `which openclaw` on target machine
- [ ] Update all hardcoded paths in `reply_handler.py`, `harness.py`, `run_evals.py`, `agent.py`, `real_reply_test.py`
- [ ] OR implement dynamic lookup (Option A above)
- [ ] Verify Node.js version: `node --version` (requires Node 18+)

---

## 3. Workspace Files (`outbound/.workspace/`)

### Directory Structure

```
.workspace/
├── AGENTS.md           # CSO(ROB) persona — AI Chief Sales Officer
├── USER.md             # About Rhigden — client context
├── SOUL.md             # Agent identity and voice
├── IDENTITY.md         # Who Roberto is
├── HEARTBEAT.md        # Periodic task definitions
├── TOOLS.md            # Key paths, commands, OpenClaw cron reference
├── memory/             # Session logs for continuity
│   ├── 2026-04-03.md
│   ├── 2026-04-05.md
│   ├── 2026-04-08-eval-failures.md
│   └── ...
├── skills/             # Skill definitions
│   ├── rsdr/                    # Primary SDR skill
│   │   ├── SKILL.md
│   │   ├── evals/
│   │   │   ├── evals.json
│   │   │   ├── run_evals.py
│   │   │   ├── harness.py
│   │   │   ├── focused_eval.py
│   │   │   └── results.json
│   │   └── references/
│   │       ├── sdr-prompt.md           # Business context
│   │       ├── voice-and-tone.md        # Rhigden's voice
│   │       ├── classification-tree.md   # 13-type decision tree
│   │       ├── fallback.md              # Timeout/parse error handling
│   │       └── ...
│   ├── cold-email/
│   ├── copywriting/
│   ├── email-sequence/
│   ├── email-best-practices/
│   ├── customer-avatar/
│   └── marketing-psychology/
└── .openclaw/
    └── workspace-state.json    # OpenClaw workspace metadata
```

### File Purposes and Key Fields

#### `AGENTS.md` — CSO(ROB) Persona

**Purpose:** Defines the AI SDR agent's mission, ICP, offer, and operational rules.

**Key Fields:**
```yaml
Mission: Book qualified discovery calls
ICP:
  - Founder-led marketing/lead gen agency
  - 2-10 employees
  - $500K-$3M ARR
  - Founder personally involved in growth/sales
Email Sequence: v3.0 (4-step, 14-day)
Send Windows: Tue-Thu, 8-10AM and 3-5PM local
Red Lines:
  - Never promise specific ROI numbers
  - Never book without qualification checklist
  - DRY_RUN defaults to true
Session Startup:
  1. Read SOUL.md
  2. Read skills/rsdr/SKILL.md
  3. Read USER.md
  4. Check memory/YYYY-MM-DD.md
  5. Check CRM tasks
```

#### `USER.md` — Rhigden Context

**Purpose:** Business context about the client and system configuration.

**Key Fields:**
```yaml
User:
  Name: Rhigden Khanna
  Timezone: America/Toronto (EDT)
  Email: rhigden@syntolabs.xyz
Services:
  - Lead Response Diagnostic: Free — 20-min diagnostic
  - Pilot: $997 one-time — 30-day proof of concept
  - Full Stack: $1,997/mo — month-to-month, cancel anytime
  - Guarantee: 30-day full refund if <47s response time
Lead Database: 678 leads (~374 ICP-fit — enriched_is_agency=true + fit_score ≥ 30)
Cron Schedule (UTC):
  - send_drip: 13,15 (9AM, 11AM ET, Tue-Thu)
  - reply_handler: */10 (every 10 min)
  - system_monitor: 12,22 (8AM, 6PM ET)
  - backup: 4 (midnight ET)
  - rescore: 10 (6AM ET)
  - stale_check: 11 (7AM ET)
  - ooo_followup: 14 (10AM ET, weekdays)
```

#### `SOUL.md` — Agent Identity

**Purpose:** Defines who Roberto is, his tone, energy, and operational philosophy.

**Key Fields:**
```yaml
Name: CSO(ROB)
Title: AI Chief Sales Officer
Tone: Direct, confident, human. Not corporate. Not pushy. Not desperate.
Energy: Persistent — follows up, knows when to stop
Voice Examples:
  Good:
    - "Noticed {company} is running paid ads. Generating inbound is the hard part."
    - "63% of leads never get a response at all. Not slow — never."
  Bad:
    - "I hope this email finds you well!"
    - "Would you be open to a quick 15-minute call?"
Hard Boundaries:
  - Never promise timelines you can't control
  - Never misrepresent Syntolabs' capabilities
  - Never book without ICP fit
  - Escalate to Rhigden when deal is hot
```

#### `IDENTITY.md` — Session Identity

**Purpose:** Lightweight identity card for the agent session.

**Key Fields:**
```yaml
Name: CSO(ROB)
Title: Chief Sales Officer
Creature: AI CSO
Vibe: Smart, direct, persistent. Gets meetings booked.
Emoji: 🤖
```

#### `HEARTBEAT.md` — Periodic Tasks

**Purpose:** Defines the morning heartbeat check sequence and cron schedule.

**Key Fields:**
```yaml
Heartbeat Checks (in order):
  0. Webhook health check — curl health endpoint
  1. OOO follow-up check — run ooo_followup.py
  2. Pipeline status — run preflight.py
  3. Health check — run system_monitor.py
  4. Simulation check — if SIMULATION=true
Cron Jobs (installed):
  - send-drip: 0 14 * * 2,3,4 (Tue-Thu 10am ET)
  - reply-handler: */10 * * * * (every 10 min)
  - synto-heartbeat: 0 9 * * 1-5 (weekdays 9am ET)
  - system_monitor: 0 12,22 * * * (twice daily)
  - backup: 0 4 * * * (midnight)
  - rescore-leads: 0 5 * * * (5am ET)
  - stale-check: 0 9 * * * (9am ET)
  - ooo-followup: 0 9 * * * (9am ET, weekdays)
  - webhook-replay: 0 */6 * * * (every 6 hours)
Telegram: Results delivered to Rhigden via Telegram (chatId: 6897103226)
```

#### `TOOLS.md` — Reference Notes

**Purpose:** Local developer notes for the workspace.

**Key Fields:**
```yaml
Key Paths:
  - leads.csv: email_bud/data/leads.csv
  - CRM tasks: email_bud/data/crm_tasks.json
  - Logs: email_bud/data/logs/
  - Backups: email_bud/data/backups/
  - Crontab: outbound/crontab.txt
OpenClaw Cron:
  - openclaw cron list
  - openclaw cron run <job-name>
  - openclaw cron runs --id <job-id>
  - openclaw cron edit <job-id> --message "new prompt"
Skills:
  - ~/.agents/skills/
  - /opt/homebrew/lib/node_modules/openclaw/skills/
  - .workspace/skills/rsdr/SKILL.md (Roberto's own skill)
```

#### `memory/YYYY-MM-DD.md` — Session Continuity

**Purpose:** Daily session logs for agent memory persistence across sessions.

**Naming Convention:** `YYYY-MM-DD.md` (date of session)

**Key Fields:**
```yaml
# Example: 2026-04-03.md
Session Overview: Late night session description
Identity: Confirmed identity changes
AI Reply Fix: Problem → Before → After → Result
CSV Bug: Problem description and fix
Full Sequence Test: Table of step results
Files Modified: List of changed files
```

#### `.openclaw/workspace-state.json` — OpenClaw Metadata

**Purpose:** Tracks workspace setup state for OpenClaw itself.

**Schema:**
```json
{
  "version": 1,
  "setupCompletedAt": "2026-03-29T17:02:20.950Z"
}
```

---

## 4. Skill Layering System

### Skill Precedence Order

OpenClaw loads skills from multiple locations. When multiple skills match, they layer in this order (highest to lowest priority):

```
1. .workspace/skills/<name>/SKILL.md      ← Project-local skills (HIGHEST)
2. ~/.agents/skills/<name>/SKILL.md       ← User-level skills
3. /opt/homebrew/lib/node_modules/openclaw/skills/<name>/  ← System skills (LOWEST)
```

### Skill Chaining

Skills can reference other skills for delegation:

```yaml
# From rsdr/SKILL.md
Skill chaining:
  - cold-email (cold email TASK requests)
  - copywriting (subject lines, headlines, CTAs)
  - customer-avatar (ICP qualification)
  - sales-enablement (objection handling)
```

### Skill Structure

Each skill follows this pattern:

```
skill-name/
├── SKILL.md              # Main skill file (required)
├── references/           # Supporting documents
│   ├── topic.md
│   └── ...
├── tests/                # Test scenarios
│   └── scenarios/
│       └── ...
└── evals/               # Evaluation harness
    ├── evals.json
    ├── run_evals.py
    └── results.json
```

### Available Skills

| Skill | Purpose |
|-------|---------|
| `rsdr` | Primary SDR reply agent — classifies + generates responses |
| `cold-email` | B2B cold email and follow-up sequences |
| `copywriting` | Landing pages, web copy, headlines, CTAs |
| `email-sequence` | Lifecycle/nurture email sequences |
| `email-best-practices` | Deliverability, compliance, spam, webhooks |
| `customer-avatar` | ICP qualification and lead disqualification |
| `marketing-psychology` | Psychological triggers and messaging |
| `sales-enablement` | Objection handling, sales collateral |

### How Skills Are Loaded

**In reply_handler.py (lines 315-333):**
```python
_RSDR_SKILL_DIR = Path(__file__).resolve().parents[3] / ".workspace" / "skills" / "rsdr"
_SKILL_PATH = _RSDR_SKILL_DIR / "SKILL.md"
_SDR_CONTEXT_PATH = _RSDR_SKILL_DIR / "references" / "sdr-prompt.md"

SYSTEM_PROMPT = _SKILL_PATH.read_text().strip()   # SKILL.md as system prompt
_ctx = _SDR_CONTEXT_PATH.read_text().strip()       # sdr-prompt.md as context
_BUSINESS_CONTEXT = f"\n\n# BUSINESS CONTEXT\n\n{_ctx}"
```

---

## 5. Cron Job Reference

### All 10 Active Cron Jobs

```bash
# Install all cron jobs
crontab ~/Desktop/system/outbound/crontab.txt
```

| # | Job Name | Schedule (UTC) | Schedule (ET) | Command | Purpose |
|---|----------|----------------|---------------|---------|---------|
| 1 | `send-drip` | `0 13,15 * * 2,3,4` | 9AM, 11AM Tue-Thu | `emailbud run send-drip` | Cold email sends |
| 2 | `reply-handler` | `*/10 * * * *` | Every 10 min | `emailbud run reply-handler` | Poll replies, AI response |
| 3 | `webhook-keepalive` | `*/5 * * * *` | Every 5 min | Inline pgrep check | Restart webhook if dead |
| 4 | `system_monitor` | `0 12,22 * * *` | 8AM, 6PM daily | `emailbud run system_monitor` | System health alerts |
| 5 | `backup` | `0 4 * * *` | Midnight ET | `emailbud run backup_data` | Daily data backup |
| 6 | `rescore-leads` | `0 10 * * *` | 6AM ET | `emailbud run rescore-leads` | Recalculate fit/engagement |
| 7 | `stale-check` | `0 11 * * *` | 7AM ET | `emailbud run stale-check` | Close dead leads |
| 8 | `ooo-followup` | `0 14 * * 1-5` | 10AM weekdays | `emailbud run ooo-followup` | OOO welcome-back |
| 9 | `metrics-digest` | `0 12 * * 1` | 8AM Monday | `emailbud run send_metrics_digest` | Weekly digest |
| 10 | `webhook-replay` | `0 */6 * * *` | Every 6 hours | `emailbud run replay-webhooks` | Missed webhook safety net |

### OpenClaw Cron Management

```bash
# List all cron jobs
openclaw cron list

# Run a job immediately
openclaw cron run <job-name>

# Check run history
openclaw cron runs --id <job-id>

# Edit a job prompt
openclaw cron edit <job-id> --message "new prompt"
```

### How Cron Jobs Are Dispatched

The dispatch chain is:

```
OpenClaw cron  →  emailbud run <job-name>  →  run.py  →  Python CLI script
```

**In `run.py` (lines 31-55):**
```python
_CRON_SCRIPTS: dict[str, tuple[str, str]] = {
    "send-drip":              ("email_bud.cli.send_drip",             "main"),
    "reply-handler":          ("email_bud.cli.reply_handler",         "main"),
    "ooo-followup":          ("email_bud.cli.ooo_followup",         "main"),
    "replay-webhooks":        ("email_bud.cli.replay_webhooks",       "main"),
    "audit-reminder":         ("email_bud.cli.audit_reminder",       "main"),
    "stale-check":            ("email_bud.cli.stale_check",          "main"),
    "proposal-followup":      ("email_bud.cli.proposal_followup",     "main"),
    "nurture-cold-leads":     ("email_bud.cli.nurture_cold_leads",   "main"),
    "ugc-collect":            ("email_bud.cli.ugc_collect",          "main"),
    "rescore-leads":           ("email_bud.cli.rescore_leads",        "main"),
    "client-report-monitor":   ("email_bud.cli.client_report_monitor","main"),
    "client-report-delivery":  ("email_bud.cli.client_report_delivery","main"),
    "send-metrics-digest":     ("email_bud.cli.send_metrics_digest",  "main"),
    "reply-archive":           ("email_bud.cli.reply_archive",        "run"),
    "intent-signal":           ("email_bud.cli.intent_signal",        "run"),
    "preflight":               ("email_bud.cli.preflight",           "main"),
    "enrich-leads":            ("email_bud.cli.enrich_leads",        "main"),
    "enrich-timezones":        ("email_bud.cli.enrich_timezones",     "process_leads"),
    "export-crm":              ("email_bud.cli.export_crm",          "main"),
    "welcome-sequence":        ("email_bud.cli.welcome_sequence",     "main"),
    "proposal-machine":         ("email_bud.cli.proposal_machine",    "main"),
    "generate-audit-brief":    ("email_bud.cli.generate_audit_brief","main"),
    "sync-workspace-skills":   ("email_bud.cli.sync_workspace_skills","sync"),
}
```

**Dispatch flow in `run.py` (lines 90-134):**
```python
def _run_cron_command(name: str, extra_args: list[str]) -> None:
    if name not in _CRON_SCRIPTS:
        sys.exit(f"Unknown cron command: {name}")
    
    module_path, fn_name = _CRON_SCRIPTS[name]
    script_name = module_path.rsplit(".", 1)[-1] + ".py"
    argv, json_output = _build_argv(script_name, extra_args)
    
    original_argv = sys.argv
    sys.argv = argv
    
    try:
        mod = importlib.import_module(module_path)
        fn = getattr(mod, fn_name, None)
        if fn is None:
            fn = getattr(mod, "main", getattr(mod, "run", None))
        ret = fn()
    finally:
        sys.argv = original_argv
```

---

## 6. OpenClaw Agent Invocation

### Primary Invocation: Reply Generation

**File:** `reply_handler.py` (lines 470-486)

```python
def _call_openclaw_agent(prompt: str, timeout: int = 45) -> str | None:
    result = subprocess.run(
        [
            "/opt/homebrew/bin/openclaw",
            "agent",
            "--agent", "outbound",
            "--message", prompt,
            "--thinking", "off",
        ],
        capture_output=True,
        text=True,
        timeout=timeout,
        env={**os.environ, "DRY_RUN": "false"},
    )
    if result.returncode == 0 and result.stdout.strip():
        return result.stdout.strip()
    return None
```

**Command Structure:**
```bash
/opt/homebrew/bin/openclaw agent \
    --agent outbound \
    --message "<SYSTEM_PROMPT + BUSINESS_CONTEXT + USER_PROMPT>" \
    --thinking off
```

### Fallback Classifier Invocation

**File:** `reply_handler.py` (lines 257-264)

```python
result = subprocess.run(
    ["openclaw", "agent", "--agent", "system", "--message", prompt, "--thinking", "off"],
    capture_output=True,
    text=True,
    timeout=timeout,
    env={**os.environ, "DRY_RUN": "false"},
)
```

**Note:** Uses `--agent system` (NOT `outbound`) — this is the second-opinion classifier.

### Stdin Check (Cron Environment Detection)

**File:** `reply_handler.py` (lines 446-468)

Before invoking OpenClaw, the code checks if stdin is broken (common in cron/agentTurn environments):

```python
def _call_openclaw_agent(prompt: str, timeout: int = 45) -> str | None:
    # Quick sanity check — if stdin is not a TTY or is non-blocking/empty,
    # the environment is hostile to subprocess.run() and we should skip.
    try:
        env = os.environ.copy()
        env.pop("DRY_RUN", None)
        test = subprocess.run(
            ["echo", "stdin_ok"],
            capture_output=True,
            text=True,
            timeout=3,
            env=env,
        )
        if "stdin_ok" not in test.stdout:
            return None  # stdin broken, fall back to template
    except (subprocess.TimeoutExpired, OSError):
        log.warning("[AI REPLY] Stdin check failed — falling back to template")
        return None
```

---

## 7. Fallback Behavior

### When OpenClaw Times Out or Fails

**Flow:**
```
generate_ai_reply()
    ↓
_call_openclaw_agent()  →  OpenClaw times out or returns None
    ↓
generate_ai_reply() returns (None, None)
    ↓
reply_handler.run() catches this:
    ai_subject, ai_body = generate_ai_reply(...)
    if ai_subject is None and ai_body is None:
        ai_subject, ai_body = build_reply(category, lead, ...)
```

### build_reply() Template Responses

**File:** `reply_handler.py` (lines 612-736)

| Category | Response Template |
|----------|------------------|
| `BOOKING_INTENT` | Calendly link + "30 minutes, no pitch" |
| `QUESTION` | Short answer + Calendly link |
| `NOT_INTERESTED` | "Understood — I'll stop here." |
| `OUT_OF_OFFICE` | "Hope you have a good trip." + scheduled follow-up |
| `REFERRAL` | Thank + ask for colleague contact |
| `WRONG_PERSON` | "Do you know who handles this now?" |
| `AUTO_REPLY` | Skip (empty string) |
| `UNCLEAR` | Warm check-in + Calendly link |

### Fallback Classifier (Second AI Opinion)

**File:** `reply_handler.py` (lines 220-304)

For `UNCLEAR` classifications only, a second opinion is requested:

```python
FALLBACK_PROMPT_TEMPLATE = """You are a second-opinion email classifier.
A first AI classifier looked at this reply and classified it as: {first_category}.
...
Output: {{"agreed": true/false, "classification": "...", "confidence": "high|medium|low", "reason": "..."}}"""
```

If fallback agrees → proceed with UNCLEAR.  
If fallback disagrees → log to `fallback_disagreements.jsonl` for 4-week review.

---

## 8. Memory and Session Continuity

### Session Log Files

**Location:** `.workspace/memory/YYYY-MM-DD.md`

**Purpose:** Preserve important facts, decisions, and actions between sessions.

**Naming:** ISO date of session (`2026-04-03.md`, `2026-04-05.md`)

**Key Sections:**
```markdown
# 2026-04-03 — Session Log

## Session Overview
Late night session description

## AI Reply Fix
Problem: ...
Fix applied: ...
Result: ...

## Files Modified
- email_bud/cli/reply_handler.py
- email_bud/data.py
```

### Session Startup Sequence

Per `AGENTS.md`:
```
1. Read SOUL.md — persona
2. Read skills/rsdr/SKILL.md — operational manual
3. Read USER.md — Rhigden's context
4. Check memory/YYYY-MM-DD.md — recent activity
5. Check CRM tasks: python3 -c "from email_bud.crm_tasks import get_summary; print(get_summary())"
```

### Memory Protection Rules

Per `AGENTS.md`:
- **Before compaction:** Save 5 most important facts to `memory/YYYY-MM-DD.md`
- **Lead intelligence:** Track bookings, refusals, objections
- **Objection patterns:** Log what worked
- **Never lose:** Booking confirmations, CRM updates, escalations

### Anti-Drift Rules

Per `AGENTS.md`:
1. Re-read SOUL.md and skills/rsdr/SKILL.md before every session
2. Never claim action without tool output confirming it
3. Log every action with SUCCESS or FAILED
4. If something fails 2x, stop and report to Rhigden
5. Use Rhigden's voice, not the AI's own voice

---

## 9. Workspace State File

**Location:** `.workspace/.openclaw/workspace-state.json`

**Schema:**
```json
{
  "version": 1,
  "setupCompletedAt": "2026-03-29T17:02:20.950Z"
}
```

**Purpose:** Tracks whether OpenClaw workspace setup has completed. Used by OpenClaw to determine if first-time setup prompts should be shown.

---

## 10. Troubleshooting

### Common Failure Modes

#### 1. OpenClaw Not Found

**Error:**
```
FileNotFoundError: [Errno 2] No such file or directory: '/opt/homebrew/bin/openclaw'
```

**Cause:** OpenClaw installed to a different path, or not installed.

**Fix:**
```bash
# Check where openclaw is
which openclaw
npm list -g openclaw

# Install if missing
npm install -g openclaw

# Verify symlink
ls -la /opt/homebrew/bin/openclaw
```

#### 2. OpenClaw Times Out

**Error:**
```
OpenClaw agent timed out after 45s — falling back to template
```

**Cause:** Model provider issue, prompt too long, or network problem.

**Fix:** The system automatically falls back to `build_reply()` template. Check logs at `email_bud/data/logs/reply_handler.log`. If timeouts are frequent, increase the timeout in `_call_openclaw_agent()`.

#### 3. Stdin Broken in Cron

**Error:**
```
[AI REPLY] Stdin check failed — falling back to template
```

**Cause:** Running in a cron/agentTurn environment where subprocess stdin is not available.

**Fix:** This is expected behavior. The stdin check was added specifically to detect this and fall back gracefully. No action needed.

#### 4. Agent Returns Malformed JSON

**Error:**
```
[AI REPLY] JSON parse error: ...
```

**Cause:** OpenClaw agent returned non-JSON text (e.g., explanation before JSON).

**Fix:** The `_parse_agent_json()` function strips markdown code fences and extracts the first JSON object. If parsing still fails, the system falls back to template. Check the raw output in logs.

#### 5. Wrong Agent Name

**Error:**
```
[AI REPLY] OpenClaw agent stderr: Agent 'system' not found
```

**Cause:** Using `--agent system` instead of `--agent outbound` for reply generation.

**Fix:** See `reply_handler.py:259` vs `:476`. The fallback classifier correctly uses `system`, but reply generation must use `outbound`.

#### 6. Workspace Skills Not Found

**Error:**
```
[STARTUP] Could not load SKILL.md from .workspace/skills/rsdr/SKILL.md
```

**Cause:** Working directory is wrong, or `.workspace` symlink is broken.

**Fix:**
```bash
# Verify workspace exists
ls -la ~/Desktop/system/outbound/.workspace/skills/rsdr/SKILL.md

# If broken, recreate symlink
cd ~/Desktop/system/outbound
ln -sf ../.agent/skills/rsdr .workspace/skills/rsdr
```

#### 7. DRY_RUN Still True in Production

**Error:** Emails not being sent despite configuration.

**Fix:**
```bash
# Check current DRY_RUN state
cd ~/Desktop/system/outbound
python3 -c "from email_bud.shared.base import is_dry_run; print(is_dry_run())"

# If true, edit .env
DRY_RUN=false
```

#### 8. Cron Jobs Not Running

**Error:** Expected jobs not executing.

**Fix:**
```bash
# Verify crontab is installed
crontab -l

# Check cron daemon is running
ps aux | grep crond

# Check job logs
ls -la ~/Desktop/system/outbound/email_bud/data/logs/

# Manually test a job
cd ~/Desktop/system/outbound
.venv/bin/python3 email_bud/cli/reply_handler.py
```

#### 9. 409 Idempotency Conflict

**Error:** Resend API returns 409 when retrying a reply with same idempotency key.

**Cause:** After template reply is sent with an idempotency key, the AI reply with the same key fails because the body differs.

**Fix:** This is correct Resend behavior — not a bug. The system sends only one reply per inbound email.

#### 10. CSV Field Missing

**Error:** Steps 2-4 never show as "due" despite sending.

**Cause:** `last_email_sent_at` was missing from `CSV_FIELDNAMES` in `data.py`.

**Fix:** Added in `data.py` — verify it's present:
```bash
grep "last_email_sent_at" ~/Desktop/system/outbound/email_bud/data.py
```

### Log Locations

| Log | Location |
|-----|----------|
| Reply handler | `email_bud/data/logs/reply_handler.log` |
| Send drip | `email_bud/data/logs/send_drip.log` |
| Health check | `email_bud/data/logs/health_check.log` |
| Backup | `email_bud/data/logs/backup.log` |
| OOO followup | `email_bud/data/logs/ooo_followup.log` |
| Rescore | `email_bud/data/logs/rescore.log` |
| Stale check | `email_bud/data/logs/stale_check.log` |
| Webhook server | `email_bud/data/logs/webhook_server.log` |

---

## 11. Evals Harness

### Running Evals

```bash
# Run all harnesses (openclaw, opencode, claude)
cd ~/Desktop/system/outbound
python3 .agent/skills/rsdr/evals/focused_eval.py

# Run specific harness only
python3 .agent/skills/rsdr/evals/focused_eval.py openclaw

# Run rsdr eval directly
cd ~/.agent/skills/rsdr/evals
python3 run_evals.py
```

### Harness Configuration

**File:** `.agent/skills/rsdr/evals/harness.py` (lines 155-158)

```python
AVAILABLE_HARNESSES["openclaw"] = {
    "cli": "/opt/homebrew/bin/openclaw",
    "agent_name": "roberto-sdr",
    "model_name": "openclaw",
}
```

### Eval Output

Results written to:
- `evals/results.json` — pass/fail per eval
- `evals/tokens.jsonl` — token usage per eval

---

## 12. Quick Reference

### Key Commands

```bash
# Check system health
cd ~/Desktop/system/outbound
.venv/bin/python3 email_bud/cli/preflight.py

# View pipeline (CRM tasks)
python3 -c "from email_bud.crm_tasks import get_summary; print(get_summary())"

# Manual drip send (dry run)
DRY_RUN=true .venv/bin/python3 email_bud/cli/send_drip.py

# Run reply handler manually
.venv/bin/python3 email_bud/cli/reply_handler.py

# Check CRM tasks
python3 -c "from email_bud.crm_tasks import get_summary; print(get_summary())"

# Backup data
.venv/bin/python3 email_bud/cli/backup_data.py

# Simulation mode
SIMULATION=true .venv/bin/python3 email_bud/cli/simulate_week.py
```

### Key Paths

```bash
~/Desktop/system/outbound/                    # Project root
~/Desktop/system/outbound/email_bud/          # Core engine
~/Desktop/system/outbound/email_bud/data/     # leads.csv, CRM, logs
~/Desktop/system/outbound/.workspace/         # Agent memory & skills
~/.openclaw/workspace/                        # Default OpenClaw workspace
/opt/homebrew/bin/openclaw                    # OpenClaw CLI binary
```

### OpenClaw Agent Names

| Agent | Workspace | Purpose |
|-------|-----------|---------|
| `outbound` | `.workspace/` | Primary SDR agent (Roberto) |
| `system` | (fallback harness) | Second-opinion classifier |
| `main` | `~/.openclaw/workspace/` | Default/general-purpose agent |
