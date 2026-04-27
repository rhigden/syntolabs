# AGENTS.md — Syntolabs Root Orchestrator (agentic-stack v0.9.0)

> This project uses the **agentic-stack** portable brain located at `.agent/`.
> All harnesses (Claude Code, OpenCode, Pi, Hermes) read from the same `.agent/`
> directory for memory, skills, and protocols.

## Startup (read in order)
1. `.agent/AGENTS.md` — the map
2. `.agent/memory/personal/PREFERENCES.md` — user conventions
3. `.agent/memory/semantic/LESSONS.md` — distilled lessons
4. `.agent/protocols/permissions.md` — hard rules

## Recall before non-trivial tasks
For deploy / ship / migration / schema / timestamp / date / failing test /
debug / refactor, FIRST run:

```bash
python3 .agent/tools/recall.py "<description>"
```

Surface results in a `Consulted lessons before acting:` block and follow them.

## Memory discipline
- Update `.agent/memory/working/WORKSPACE.md` as you work.
- After significant actions, run
  `python3 .agent/tools/memory_reflect.py <skill> <action> <outcome>`.
- Never delete memory entries. Archive only.
- Quick state: `python3 .agent/tools/show.py`.
- Teach a rule in one shot:
  `python3 .agent/tools/learn.py "<rule>" --rationale "<why>"`.

## Hard rules
- No force push to `main`, `production`, or `staging`.
- No modification of `.agent/protocols/permissions.md`.
- Blocked means blocked.

---

## Workspace

Multi-project monorepo. Read the project's `CLAUDE.md` before acting in that project. Shared business context lives in `context/` — single source of truth for offer, ICP, sequences, rules.

| Agent | Name | Workspace | Focus |
|-------|------|-----------|-------|
| CO-CEO | Bart | `.workspace/` | Strategy, routing, coordination |
| CSO | Roberto / RSRDR | `outbound/.workspace/` | Cold email, replies, booking, CRM |
| CMO | Bret | `growth/.workspace/` | Content, marketing, research |
| CTO | Fletcher | `landingpage/` | Next.js site, Cal.com, tech stack |
| RevOps | — | `operations/.workspace/` | SOPs, proposals, business context |

| Project | Focus | CLAUDE.md |
|---------|-------|-----------|
| `outbound/` | Cold email engine (Python) | `outbound/CLAUDE.md` |
| `landingpage/` | Next.js 16 website (bun) | `landingpage/CLAUDE.md` |
| `growth/` | Content & marketing | `growth/CLAUDE.md` |
| `operations/` | SOPs & business context | `operations/CLAUDE.md` |

No CI/CD. No GitHub Actions. Deploy landingpage via `vercel`.

## Pi Subagents

Pi has no native `sessions_send` or `sessions_spawn`. Each agent is a separate Pi instance in its own workspace.

**Spawn an agent:**
```bash
# From projects/syntolabs/
.pi/tools/spawn.sh <agent>

# Examples:
.pi/tools/spawn.sh roberto   # CSO — cold email, CRM
.pi/tools/spawn.sh bret      # CMO — content, marketing
.pi/tools/spawn.sh fletcher  # CTO — landing page, tech
.pi/tools/spawn.sh revops    # RevOps — SOPs, proposals
```

**Windows (PowerShell):**
```powershell
.pi/tools/spawn.ps1 roberto
```

**Manual (if spawn script missing):**
```bash
cd outbound/.workspace && pi   # Roberto
cd growth/.workspace && pi     # Bret
cd landingpage && pi           # Fletcher
cd operations/.workspace && pi # RevOps
```

**Communication:** Agents share state through `.agent/memory/`, `context/`, and CRM files — not direct messaging.

## Outbound Engine (Python 3.13)

**Venv auto-enforcement** — do NOT `source .venv/bin/activate`. Scripts check `sys.executable` and re-exec via the correct interpreter. Always run as `python3 email_bud/cli/<script>.py` from `outbound/`.

**Locking** — `_save_csv()` in `email_bud/data.py` does NOT acquire `.leads.lock`. Callers must hold the lock via non-blocking `fcntl.LOCK_EX | fcntl.LOCK_NB` with 10s timeout loop. Clear orphaned locks on macOS: `rm -f path/.leads.lock`.

**DRY_RUN** defaults to `True` — never change programmatically.

**Entry gate** for cold emails: `enriched_success = "true"` AND `fit_score >= 30` AND `pipeline_stage IN ("lead", "mql", "sql")` required before Step 1.

**System monitor:** `python3 email_bud/cli/system_monitor.py` checks webhook health, Resend domain verification, and sends Telegram alerts via `openclaw system event`.

**Auto-Funnel:** `start_webhook.py` automatically starts Tailscale Funnel if not already running.

**Tracking:** Dual tracking — Resend webhook (`handle_opened`) + tracking pixel (`/track/open/<lead_id>` and `/track/open?e=`). Both call `increment_lead_field` directly. Open tracking bypass available.

**MQL write:** `send_drip.py` writes `pipeline_stage="MQL"` on first successful send.

**Data store** — `leads.csv` (not a database). All CRM data flows through `email_bud/data.py`.

### Commands

```bash
# From outbound/ directory:
emailbud                           # TUI launcher
emailbud status                    # Pipeline + funnel dashboard
emailbud leads                    # Paginated lead list

python3 -m pytest                  # Run tests
python3 -m pytest tests/email/test_data.py  # Single test file
mypy --strict                      # Typecheck
ruff check .                       # Lint
ruff format .                      # Format

python3 email_bud/cli/send_drip.py                    # Cold email drip (Tue/Thu)
python3 email_bud/cli/reply_handler.py                # AI reply classifier + responder
python3 email_bud/cli/start_webhook.py                # Webhook server (port 5000)
python3 email_bud/cli/send_drip.py --force-send X@Y.com  # Smoke test one lead (requires DRY_RUN=false)
```

### Test Gotcha

`tests/conftest.py` pre-injects mocked `email_bud.send` and `email_bud.data` into `sys.modules` to avoid stdlib `email` shadow collision. Don't import `email_bud.send` or `email_bud.data` directly in test files — use the `mock_send` and `mock_data` fixtures.

### rsdr Skill

Lives at `.agent/skills/rsdr/` (NOT in the public `syntolabs-sdr-engine` repo).

```bash
python3 .agent/skills/rsdr/evals/focused_eval.py              # Run all evals
python3 .agent/skills/rsdr/evals/focused_eval.py openclaw     # Single harness
```

## Landing Page (Next.js 16, bun, React 19)

Uses **bun** (not npm). Uses **Tailwind v4** + **Framer Motion** + **Cal.com embed**.

```bash
bun dev                 # Dev server
bun build               # Production build
bun lint                # Lint
bun run format          # Prettier format
bun run format:check    # Prettier check
vercel                  # Preview deploy
vercel --prod           # Production deploy
```

Env setup: `cp .env.example .env.local` (requires `NEXT_PUBLIC_CAL_LINK*` and `RESEND_API_KEY`).

## Skills Architecture

Skills live in `.agent/skills/` (root) — add new skills ONLY there. Agent workspaces symlink to curated subsets:

```bash
# Add skill to Roberto (outbound):
cd outbound/.workspace/skills && ln -s ../../../.agent/skills/<name> <name>

# Add skill to Bret (growth):
cd growth/.workspace/skills && ln -s ../../../.agent/skills/<name> <name>

# Add skill to RevOps (operations):
cd operations/.workspace/skills && ln -s ../../../.agent/skills/<name> <name>
```

Use the `find-skills` skill to discover existing skills matching a use case.

## Critical Rules

1. `DRY_RUN` defaults to `True` — never change programmatically
2. Never mark a lead as sent before Resend confirms success
3. Verify all webhook payloads with `RESEND_WEBHOOK_SECRET`
4. Never commit `.env` files or secrets
5. Every outbound script must: venv enforcement + `load_dotenv()` + `is_dry_run()` check + file logging
6. If business knowledge changes, update `context/` — not workspace copies
