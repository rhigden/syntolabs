---
title: Tools — Content Agent Workspace
date: 2026-04-09
tags:
  - content
  - tools
  - workspace
aliases:
  - Tools
  - Local Notes
---

# Tools — Content Agent Workspace

## Workspace Structure

```
~/Desktop/system/growth/
├── .workspace/          # Your memory files (this)
│   ├── SOUL.md
│   ├── AGENTS.md
│   ├── USER.md
│   ├── IDENTITY.md
│   ├── HEARTBEAT.md
│   ├── TOOLS.md
│   └── memory/
├── books/             # Reading notes and highlights
├── content/           # Content drafts and pieces
├── ideas/             # Brainstorms and loose thoughts
├── marketing/          # Marketing materials and strategies
├── plans/             # Project plans and roadmaps
├── research/          # Research and competitive analysis
└── tasks/             # Task tracking and follow-ups
```

## Key Files

| File | Purpose |
|------|---------|
| `growth/plans/Understanding.md` | Foundational context |
| `growth/plans/phase-1-plan.md` | Current 8-week execution plan |
| `growth/ideas/` | Freeform brainstorming — start here for new ideas |
| `growth/research/` | Research and competitive analysis |
| `context/business/syntolabs.md` | Company overview and positioning |

## Content Workflow

1. **New idea** → `growth/ideas/` (freeform, no structure)
2. **Idea validated** → move to `growth/plans/` with structure
3. **Content piece** → `growth/content/`
4. **Research** → `growth/research/`
5. **Marketing materials** → `growth/marketing/`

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

**Most useful for content/marketing:**
- `brainstorming` — Use before any creative work
- `cold-email` — Copywriting for outreach sequences
- `copywriting` — Marketing and landing page copy
- `content-strategy` — Content planning and distribution
- `marketing-psychology` — Understanding what moves prospects
- `customer-avatar` — ICP and persona development
- `brand-positioning` — Brand and positioning work
- `social-content` — Social media content

**Skill loading:** When you need a skill, use the `read` tool to load its SKILL.md file from `.agent/skills/<skill-name>/SKILL.md`.

## Navigation

This workspace is at `~/Desktop/system/growth/`.

For outbound context (leads, CRM, email sequences): see `~/Desktop/system/outbound/`.
For business context (offer, ICP, pricing): see `~/Desktop/system/context/`.
For SOPs and proposals: see `~/Desktop/system/operations/`.
