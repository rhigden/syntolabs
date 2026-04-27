---
title: "Session — 2026-04-02 Repo Cleanup"
date: 2026-04-02
tags:
  - memory
  - outbound
  - cleanup
aliases:
  - "2026-04-02-repo-cleanup"
  - "2026-04-02"
---

# Session — 2026-04-02 Repo Cleanup

## Repo Cleanup — P0/P1/P2 Misalignments Fixed

### P0 Fixes
- **`ops/sequence.md` wrong path** in `CLAUDE.md` → corrected to `ops/context/sequence.md`
- **`webpage/` → `landing-page/`** directory rename + updated all references in `USER.md`, `TOOLS.md`, `CLAUDE.md`

### P1 Fixes
- **Lead count stale** (910 → 1,055) updated in `CLAUDE.md`, `USER.md`, `ops/context/syntolabs.md`
- **Empty `leads-exported.csv`** (0 bytes) — deleted
- **`cron-fix-guide.md`** — archived as `.ARCHIVED` (stale, misleading)
- **`synco/README.md`** — fixed 4 script path references from `scripts/run_synco_research.py` → `email_bud/cli/run_synco_research.py`
- **`email_bud/ops/`** empty placeholder dirs — removed entirely

### P2 Fixes
- **`content_distribution_pipeline.py`** — deleted (broken draft, subset of `content_distribution.py`)
- **`.workspace/TOOLS.md`** — fixed stale paths: `email_ops/` → `email_bud/`, removed phantom `scripts/`
- **`.workspace/USER.md`** — fixed `email_ops.crm_tasks` → `email_bud.crm_tasks`, fixed sequence.md path
- **`.workspace/AGENTS.md`** — fixed `scripts/sync_workspace_skills.py` → `email_bud/cli/sync_workspace_skills.py`

### Remaining P2 (needs manual decision)
- Content distribution duplication — `content_distribution.py` (793 lines) kept, `content_distribution_pipeline.py` deleted

### Files Removed
- `email_bud/data/leads-exported.csv`
- `email_bud/cli/content_distribution_pipeline.py`
- `email_bud/ops/` (entire directory tree)

### Files Archived
- `ops/sops/cron-fix-guide.md` → `ops/sops/cron-fix-guide.md.ARCHIVED`

### Directory Renamed
- `webpage/` → `landing-page/`
