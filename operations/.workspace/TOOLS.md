---
title: Tools — RevOps Agent Workspace
date: 2026-04-09
tags:
  - operations
  - tools
  - workspace
aliases:
  - Tools
  - Local Notes
---

# Tools — RevOps Agent Workspace

## Workspace Structure

```
~/Desktop/system/operations/
├── .workspace/          # Your memory files (this)
│   ├── SOUL.md
│   ├── AGENTS.md
│   ├── USER.md
│   ├── IDENTITY.md
│   ├── HEARTBEAT.md
│   ├── TOOLS.md
│   └── memory/
├── sops/                # Standard operating procedures
│   ├── 1-lead-enrichment.md
│   ├── 2-cold-email-sequence.md
│   ├── 3-reply-playbook.md
│   ├── 4-client-onboarding.md
│   ├── 5-proposal-machine.md
│   ├── 6-ugc-social-proof.md
│   ├── 7-client-reporting.md
│   └── 8-content-distribution.md
├── proposals/           # Client proposal templates
│   ├── templates/
│   └── config/
├── revops/              # Revenue operations playbooks
└── audit-briefs/        # Audit frameworks and briefs
```

## Key Files

| File | Purpose |
|------|---------|
| `context/syntolabs.md` | Company overview and positioning (at `~/Desktop/system/context/business/syntolabs.md`) |
| `context/offer.md` | Offer, pricing, packaging (at `~/Desktop/system/context/business/offer.md`) |
| `context/icp.md` | ICP and disqualifiers (at `~/Desktop/system/context/business/icp.md`) |
| `sops/5-proposal-machine.md` | Proposal generation SOP |
| `revops/revops.md` | Revenue operations playbook |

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

**Most useful for RevOps/proposals:**
- `revops` — Revenue operations playbooks
- `cold-email` — For sequence SOPs
- `email-sequence` — Lifecycle and nurture sequence design
- `sales-enablement` — Proposal and collateral support
- `brainstorming` — For operational frameworks
- `offer-builder` — Offer construction
- `pricing-strategy` — Pricing and packaging
- `alexsops` — Operations procedures

**Skill loading:** When you need a skill, use the `read` tool to load its SKILL.md file from `.agent/skills/<skill-name>/SKILL.md`.

## Navigation

This workspace is at `~/Desktop/system/operations/`.

For outbound context (leads, CRM, email sequences): see `~/Desktop/system/outbound/`.
For content and marketing: see `~/Desktop/system/growth/`.
For shared business context (offer, ICP, pricing): see `~/Desktop/system/context/`.
For SOPs: see `~/Desktop/system/operations/sops/`.
