---
title: Daily Workflow
date: 2026-04-02
tags:
  - workflow
  - daily-operations
  - outbound
aliases:
  - Email Workflow
  - Outbound Workflow
---

# Daily Workflow

> [!tip] Two goals per day: **send 20 highly personalized emails** and **do one thing that builds trust with a real human**. Volume is not the strategy. Relevance is.

---

## How to Navigate

Open the TUI with `emailbud` (no args). Use `↑ ↓ ← →` to move, `↵` (Enter) to select, `q` to quit at any time.

---

## Morning Block

### 1. Send Yesterday's Replies

**Tone:** Founder to founder. Direct. No templates. Research-backed answers.

| Reply Type | Response | Time |
|------------|----------|------|
| Booking intent ("can we talk", "book") | Send Calendly link immediately | <2 hours |
| Question | Personal reply with value | <4 hours |
| Not interested | Acknowledge briefly, close cleanly | Same day |
| Out of office | Note, wait for return | When back |
| Wrong person | Find correct contact, update CSV | Same day |

**How to find replies:**
1. `emailbud` → **View Leads** → scroll to `status = replied` → find lead ID
2. `emailbud` → **Inspect Lead** → enter ID → see full lead + sequence timeline

**How to act on a reply:**
- **Booked a call?** Keep going, they're in the pipeline.
- **Needs a reply?** Open your email, reply directly. Then mark as replied:
  `emailbud` → **Inspect Lead** → enter ID → note the reply details
- **Not interested?** Mark as replied to stop the sequence:
  `emailbud` → `mark-replied` → enter ID

---

### 2. Lead Response Audit — Daily Deliverable

Pick 3 prospects from the pipeline. For each one:
1. Check their website for a contact or lead intake form
2. Submit a lead or check how fast they respond to inquiries (test manually or review publicly available signals)
3. Screenshot the response time or the gap evidence
4. Prepare a 2-page doc: their current response time → what 47 seconds looks like → what the gap is costing them

This doc becomes the free audit offer for Step 3 of the sequence. It also becomes a conversation starter for community posts and partnership DMs.

**Target:** 3 audit docs per day, Mon–Fri. By end of Week 2: 30 docs ready.

---

### 3. Preview Before Sending

`emailbud` → **Preview** → shows the emails queued for today. Check:
- Personalization is real, not generic
- Subject line fits the lead
- Copy reflects the single-module offer (Outbound Engine only)
- DRY_RUN is still True (always verify before stepping into send)

---

## Email Block

### 4. Send Emails

`emailbud` → **Send Emails** → stepped flow:

1. **Discover** — shows how many leads are due and the step breakdown. Confirm to continue.
2. **Preview** — shows who's getting what email. Confirm to continue.
3. **Send** — sends one at a time, 2 min gap between each. Watch for errors.

**Rules:**
- If interrupted mid-send, DRY_RUN flips back to True automatically
- Watch Resend dashboard for bounces/delivery confirmations
- If bounce rate spikes, pause immediately
- **Target: 20 emails/day** — quality over volume. Each email should be genuinely personalized. If it reads like a blast, don't send it.

### 5. Mark Replies Throughout the Day

When a lead replies, stop their sequence immediately:
`emailbud` → **Mark Replied** → enter lead ID

---

## Afternoon Block

### 6. Partnership Outreach — 30 min/day

DM 1–2 consultants, coaches, accountants, or fractional operators who sell to agencies.

**Not a pitch.** A question. Something like:
> "Hey [name], I work with agency founders on their lead response systems. Do your clients ever deal with leads going cold before they can follow up?"

Goal: start a conversation. The 60/40 rev split offer comes after they express the problem exists.

**Where to find them:** LinkedIn, agency masterminds, coaching community directories, podcast guest lists for agency-focused shows.

**Target:** 5 partnership DMs per week.

---

### 7. Community Engagement — 30 min/day

Find 2–3 posts from agency founders in Reddit (r/marketing, r/digital_marketing, r/agency), Facebook groups (agency founder communities), or Slack communities.

**Not pitching.** Answering questions. If someone asks about lead follow-up, CRM setup, outbound tools — give a real answer. Include a number if relevant ("industry avg response time is 2.7 hours, most agencies I talk to are at 3-4 hours"). No links to Syntolabs unless directly asked.

Goal: show up as someone who knows this problem. Trust compounds over time.

**Target:** 3 posts/comments per day, Mon–Fri.

---

### 8. Check Status

`emailbud` → **Status** — see:
- Pipeline: Lead / MQL / SQL / Opportunity / Won / Lost
- Email Funnel: Ready / Sent / Replied / Bounced
- Sequence Progress: how many leads are at each step

### 9. Metrics Review

```bash
python3 scripts/metrics.py --view marketing
```

Watch: Step 1→5 drop-off, open/click/reply rates, new MQLs and SQLs.

### 10. Export for Excel CRM (Weekly)

```bash
python3 scripts/export_crm.py --open
```

---

## Enrichment (As Needed)

When new leads are added to the CSV and need enrichment:
`emailbud` → **Enrich**

Preview before running:
```bash
python3 scripts/enrich_leads.py --preview --max 10
```

Don't run enrichment while actively sending emails.

---

## When Things Break

| Problem | What to Do |
|---------|------------|
| No leads due | `emailbud` → **View Leads** → check `enriched_success = true` and step = 0 |
| Bounce spike | Pause sends, check DNS auth in Resend dashboard |
| Reply not in lead record | `emailbud` → **Mark Replied** → enter ID |
| Something looks wrong in a lead | `emailbud` → **Inspect Lead** → enter ID → full timeline |
| reply_handler cron broken | Check cron logs, verify handler script runs on schedule |
| stale_check cron broken | Check cron logs, verify stale lead detection is firing |
| nurture_cold_leads cron broken | Check cron logs, verify cold lead re-entry logic |

---

## Weekly Rhythm

| Day | Focus |
|-----|-------|
| Monday | Send 20, 3 audit docs, community engagement, check reply volume |
| Tuesday | Send 20, 3 audit docs, partnership DMs, follow up on Monday's replies |
| Wednesday | Send 20, 3 audit docs, community engagement, test report delivery |
| Thursday | Send 20, 3 audit docs, partnership DMs, follow up on outstanding replies |
| Friday | Send 20, metrics review, pipeline forecast, community engagement |

---

## Key Numbers

| Metric | Daily | Weekly |
|--------|-------|--------|
| Emails sent | 20 | 100 |
| Emails personalized | 20/20 | 100/100 |
| Lead response audit docs | 3 | 15 |
| Community posts/comments | 3 | 15 |
| Partnership DMs | 1–2 | 5 |
| Replies (target) | — | ~2% of sends |
| Discovery calls booked | — | 1–2 |
| Audits delivered | — | 3–5 |

---

## DRY_RUN

DRY_RUN is always `True` by default. Rhigden flips it to `False` only when sitting at the keyboard, ready to watch sends go out. Flipped back to `True` immediately after.

---

## TUI Cheatsheet

| Action | How |
|--------|-----|
| Open TUI | `emailbud` |
| Quit | `q` at any screen |
| Navigate menu | `↑ ↓ ← →` |
| Select | `↵` (Enter) |
| Check pipeline | **Status** |
| Preview emails | **Preview** |
| Send emails | **Send Emails** → stepped confirm flow |
| Find a lead | **View Leads** → paginated, filterable |
| Inspect one lead | **Inspect Lead** → full timeline |
| Mark replied | **Mark Replied** → enter ID |
| Run enrichment | **Enrich** |
| Export CSV | **Export** |

---

*Daily reminder: 20 personalized emails + 3 audit docs + 30 min community + 30 min partnerships. Volume is not the strategy.*
