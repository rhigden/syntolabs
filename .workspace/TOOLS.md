---
title: Tools — Root Workspace
date: 2026-04-09
tags:
  - orchestrator
  - tools
  - workspace
aliases:
  - Tools
  - Local Notes
---

# Tools — Root Workspace

## Project Structure

```
~/Desktop/system/           # Root — Orchestrator workspace
├── context/                # Shared business context (all agents read this)
│   ├── business/           # Syntolabs, offer, ICP
│   ├── ops/                # Sequences, SOPs, RevOps
│   ├── marketing/          # Content strategy
│   └── website/            # Landing page state
├── outbound/               # CSO(ROB) — cold email engine
│   ├── email_bud/          # Core email automation
│   └── .workspace/         # CSO(ROB)'s memory files
├── landingpage/            # Frontend Agent — Next.js website
├── growth/synco/           # Content Agent — content & marketing
│   └── .workspace/         # Content Agent's memory files
├── operations/             # RevOps Agent — SOPs, proposals
│   └── .workspace/         # RevOps Agent's memory files
├── .agent/skills/         # Shared skills (83+ skills)
└── .workspace/             # Root Orchestrator's memory files (this)
```

## Key Paths

| Path                                                      | Purpose                              |
| --------------------------------------------------------- | ------------------------------------ |
| `~/Desktop/system/context/`                               | Shared business context — start here |
| `~/Desktop/system/outbound/email_bud/data/leads.csv`      | Lead database                        |
| `~/Desktop/system/outbound/email_bud/data/crm_tasks.json` | CRM tasks                            |
| `~/Desktop/system/operations/sops/`                       | Standard operating procedures        |
| `~/Desktop/system/growth/synco/plans/`                    | Plans and roadmaps                   |
| `~/Desktop/system/growth/synco/ideas/`                    | Freeform brainstorming               |
| `~/Desktop/system/growth/synco/content/`                  | Content drafts                       |

## Agent Routing

| Task                         | Agent          | Workspace                  |
| ---------------------------- | -------------- | -------------------------- |
| Cold email, replies, booking | CSO(ROB)       | `outbound/.workspace/`     |
| Content, marketing, research | Content Agent  | `growth/synco/.workspace/` |
| Proposals, SOPs, RevOps      | RevOps Agent   | `operations/.workspace/`   |
| Website, Next.js, Cal.com    | Frontend Agent | `landingpage/`             |

## Session Management

```bash
# List active sessions
openclaw sessions list

# Send to a specific session
openclaw sessions send <session-key> <message>

# Spawn a new agent
openclaw agent spawn --name <name> --workspace <path>
```

## Git Operations

```bash
# Check status across all workspaces
cd ~/Desktop/system && git status

# Commit all changes
cd ~/Desktop/system && git add -A && git commit -m "message"

# Push
cd ~/Desktop/system && git push

# Check diff
cd ~/Desktop/system && git diff
```

## Skills

Skills are auto-discovered by OpenClaw. The system prompt includes a compact skills list (name + description + location). Skill instructions are **NOT** included by default — use the `read` tool to load a skill's `SKILL.md` when needed.

### Skill Locations (by precedence — highest first)

| Location             | Path                          | What lives here                           |
| -------------------- | ----------------------------- | ----------------------------------------- |
| Workspace skills     | `<workspace>/skills/`         | Workspace-specific skill overrides        |
| Project agent skills | `<workspace>/.agent/skills/` | Skills scoped to this workspace's project |
| Managed skills       | `~/.openclaw/skills/`         | Shared across all agents on this machine  |
| Extra dirs           | `skills.load.extraDirs`       | Additional configured skill directories   |

### How to Use a Skill

When a skill is relevant to your task:

1. The skills list is in your system prompt (name + description + path)
2. Use `read` to load the skill's `SKILL.md`: `read("path/to/SKILL.md")`
3. Follow the instructions in the skill file

### Configured ExtraDirs (83+ skills available)

The following skill directories are configured in `skills.load.extraDirs`:

- `/Users/guestr/Desktop/system/.agent/skills` — root repo skills (83 skills)
- `/Users/guestr/Desktop/system/growth/.agent/skills` — growth workspace skills
- `/Users/guestr/Desktop/system/operations/.agent/skills` — operations workspace skills
- `/Users/guestr/Desktop/system/outbound/.agent/skills` — outbound workspace skills
- `/Users/guestr/Desktop/system/outbound/.workspace/skills` — CSO(ROB) workspace-specific skills

**Global skills:** `~/.config/opencode/skills/` (55 additional skills — OpenCode ecosystem)

### Skill Discovery

When OpenClaw starts, it scans all skill directories and builds a list. If a skill name conflicts across directories, precedence is:
`<workspace>/skills/` > `<workspace>/.agent/skills/` > `~/.openclaw/skills/` > extraDirs
