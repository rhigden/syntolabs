---
title: Bob's Journey
date: 2026-04-02
tags:
  - case-study
  - demo
  - full-stack
aliases:
  - Bob Mercer Demo
  - Northbound Media Demo
---

# Bob's Journey — Syntolabs Full System Demo

**Avatar:** Bob Mercer — Founder of Northbound Media
**Date:** March 2026
**ICP Match:** Founder-led performance marketing agency, 8 employees, ~$1.2M ARR
**Goal:** Demonstrate the complete 5-module Syntolabs system

---

## The Setup

Northbound Media is a 3-year-old performance marketing agency in Chicago. Bob runs it with a 7-person team. They're good at bringing in leads for their clients — but their own outbound is a mess. No follow-up system. Proposals take 2 days to write. Client reporting is a Google Sheet that takes every Friday to update. They're winning clients but the ops behind it is costing them 15+ hours a week.

Bob found Syntolabs through a cold email sequence.

---

## Module 1 — The Outbound Engine

### Step 1 — Cold Email (Day 0)

Bob receives a cold email from Rhigden at Syntolabs:

> **Subject:** proposal chaos
>
> Hey Bob,
>
> The average agency responds to new leads in 2.7 hours. Their best leads are already gone by then.
>
> Proposals that take 3 days. Follow-ups that never happen. Reporting that eats every Friday.
>
> We rebuild the ops layer — outbound, proposals, UGC, reporting — as a system. Live in 48 hours. Then we stay.
>
> 47-second response times. 15 hours a month back. Or we refund.
>
> Worth 15 minutes to map where yours is quietly costing you?
>
> Rhigden
> Syntolabs

This email was sent by `send_drip.py` — Bob was identified as due (fit_score 85, enriched_success true, at step 0). It threaded correctly into his inbox as a new conversation.

### Step 2 — No Reply (Day 0–3)

Bob opens the email (open tracking fires, `open_count` updated to 1 in leads.csv via Resend webhook). He doesn't reply.

`send_drip.py` checks Bob's record every run. After 3 days, `is_lead_due()` returns True. Bob is due for Step 2.

### Step 2 — Follow-Up (Day 3)

> **Subject:** 3 hours → 10 min
>
> Hey Bob,
>
> One of our agency clients was spending 3 hours on every proposal — writing from scratch, formatting, chasing signatures.
>
> We built him a Proposal Machine. A 30-minute discovery call now turns into a sent proposal in under 10 minutes. Not a template. Not AI that hallucinates. A system built around how he actually works.
>
> Same thing for agencies like Northbound Media. The build takes 48 hours. Then it's running every time you close a call.
>
> If it doesn't save you 15+ hours in the first month, we refund — no questions asked.
>
> Book directly: cal.com/rhigden-sonam-sherpa/discovery-call
>
> Rhigden
> Syntolabs

### Step 3 — Reply (Day 5)

Bob replies:

> **Subject:** Re: 3 hours → 10 min
>
> Hey Rhigden — this is actually interesting. We've been meaning to fix this for a year. We spent 3 hours on a proposal last week and it still went cold.
>
> Can we talk Thursday?

**What happens behind the scenes:**
1. Resend webhook fires `email.received` → Flask server at `:5000`
2. `reply_handler.py` detects Bob's reply (runs every 15 min)
3. Classifies as **BOOKING_INTENT** — "Can we talk" matches keyword trigger
4. Spawns OpenClaw sub-agent → generates contextual reply in Rhigden's voice (~6s)
5. Reply sent as threaded In-Reply-To, confirming the Calendly link
6. CRM task created: `BOOKING_INTENT` with 2hr SLA
7. Bob receives confirmation email with Calendly link
8. `update_lead()`: status → replied, pipeline_stage → SQL

Bob books the call. Calendly webhook fires → Bob's record updated with `audit_booked_at = now`, moved to SQL pipeline stage.

---

## Module 2 — Proposal Machine

### Discovery Call (Day 7)

Bob and Rhigden talk for 30 minutes. Key takeaways from the call:

- **Pain:** Proposals take 2-3 days, mostly because they rewrite the same sections
- **Current state:** Google Docs templates, manually personalized, sent as PDF
- **Budget:** $800/mo retainer feels right, can approve within 30 days
- **Timeline:** Want it running before Q3 push
- **ICC match:** High — they're already referring leads but losing them to slow follow-up

Rhigden's notes go straight into `proposal_generate.py`:

```bash
python3 scripts/proposal_generate.py \
  --lead-id 412 \
  --notes "Bob Northbound Media. Proposals 2-3 days. Google Docs templates. 7-person agency. Budget $800/mo. Want live before Q3. High ICP fit — referral source already working."
```

**What happens:**
1. `proposal_assess_lead.py` → qualifies Bob: **proceed**
2. `extract_call_insights.py` → parses notes → structured data
3. `build_proposal.py` → fills proposal template with Bob's specifics, pulls relevant case study (Syntolabs' work with a Chicago agency that cut proposal time from 3 days to 8 minutes)
4. Draft saved to `ops/proposals/drafts/northbound-media-2026-03-12.md`

Rhigden reviews the draft, approves it.

### Proposal Sent (Day 7, 2 hours after call)

```bash
python3 scripts/proposal_send.py --lead-id 412
```

- Renders as branded HTML
- Sent via Resend to Bob
- CRM task created: Proposal Sent
- Pipeline stage: Proposal

Bob receives:

> **Subject:** Proposal for Northbound Media — Outbound + Proposal Machine
>
> Bob,
>
> As you said Thursday — proposals that take 3 days are killing your close rate. By the time you send one, the deal is cold.
>
> Here's what we'd build for Northbound Media...
>
> [Full proposal rendered]

### Post-Proposal Follow-Up (Day 9, 12, 17)

`proposal_followup.py` runs daily. Bob hasn't replied.

- **Day 9:** First follow-up — check-in, no pressure
- **Day 12:** Second follow-up — social proof (another agency case study)
- **Day 17:** Final follow-up — permission close

On Day 19, Bob replies:

> Rhigden — sorry for the delay. Vacation. We're in. Let's start Monday.

`reply_handler.py` catches the reply, classifies it, sends warm confirmation. Pipeline stage → Closed Won. CRM task created: deal closed.

---

## Module 3 — UGC + Social Proof

### 6 Weeks In — First Win

Northbound Media's outbound engine is live. Bob sends a Slack message to Rhigden:

> "Got our first reply from a cold lead in 3 months. The response time thing is real."

Rhigden forwards this to `ugc_collect.py`:

```bash
python3 scripts/ugc_collect.py --lead-id 501 \
  --note "Bob confirmed outbound engine generating replies. First warm lead in 3 months."
```

**What happens:**
1. Reply formatted into testimonial: *"Got our first reply from a cold lead in 3 months..."*
2. Saved to `ops/proof-library/testimonials/northbound-2026-04-20.md`
3. CRM task created: `TESTIMONIAL_REVIEW`

Rhigden reviews → approves. `ugc_publish.py` runs:

```bash
python3 scripts/ugc_publish.py --lead-id 501 --approve
```

10 content formats generated and saved to `ops/proof-library/content-packs/northbound-win-2026-04-20/`:

1. **LinkedIn post** — Northbound case study snippet
2. **Twitter/X thread** — 3-tweet thread on cold email response times
3. **Email newsletter blurb** — 150-word paragraph for Syntolabs newsletter
4. **Case study excerpt** — 1-page PDF-ready section
5. **Testimonial card** — branded image graphic with Bob's quote
6. **Video script** — 60-second script for LinkedIn video
7. **Ad creative copy** — 3 ad variations for Meta/LinkedIn
8. **Homepage quote** — placed on syntolabs.xyz
9. **Proposal appendix** — proof point for future proposals
10. **Social proof badge** — "Trusted by agencies like Northbound Media"

---

## Module 4 — Client Reporting

### Onboarding Northbound (Day 1 of Retainer)

Rhigden runs the reporting setup:

```bash
python3 scripts/client_reporting_setup.py --client northbound-media
```

Interactive 4-step wizard:
1. Connect GA4 → Northbound's client portal
2. Connect Meta Ads API → campaign data
3. Connect LinkedIn Campaign Manager → ad performance
4. Choose template → branded weekly report format
5. Test delivery → test email sent to Rhigden
6. Activate → live

### Weekly Delivery (Every Friday)

```bash
python3 scripts/client_report_delivery.py --client northbound-media
```

Bob receives every Friday at 9am ET:

> **Subject:** Northbound Media — Weekly Performance Report
>
> **This week:** Pipeline generated: 23 new leads. Response time avg: 48 seconds. 3 proposals sent, 1 closed.
>
> [Full branded report with charts, GA4 data, ad performance]

**Wednesday health check:**

`client_report_monitor.py` runs every Wednesday:
- Checks GA4 connection → ✅
- Checks Meta API → ✅
- Checks LinkedIn API → ✅
- If any fails → CRM task created: `PIPELINE_ALERT`, Rhigden fixes before Friday delivery

Bob never sees a broken report.

---

## Module 5 — Content Distribution

### Syntolabs' Own Outbound (Irony Intended)

Rhigden takes Bob's testimonial (from Module 3) and distributes it across Syntolabs' own channels:

```bash
python3 scripts/distribute_content.py \
  --content-pack northbound-win-2026-04-20 \
  --channels linkedin,twitter,email,ads
```

Output: 2-week distribution calendar:

| Day | Channel | Content |
|-----|---------|---------|
| Mon | LinkedIn | Case study post (1,200 words) |
| Tue | Twitter | 3-tweet thread from testimonial |
| Wed | Email | Newsletter segment (~150 words) |
| Thu | LinkedIn | Ad creative copy (variation A) |
| Fri | Email | Nurture sequence inclusion |
| Mon+7 | Twitter | Ad creative copy (variation B) |
| ... | ... | ... |

All generated from the single testimonial Bob gave. No extra writing. Syntolabs' content machine runs on proof generated from Module 3.

---

## The Full Loop

```
Module 1 (Outbound)
    ↓ Bob replies, books call
Module 2 (Proposal Machine)
    ↓ Deal closes
Module 3 (UGC + Social Proof)
    ↓ Bob's win captured → 10 content formats
Module 4 (Client Reporting)
    ↓ Weekly delivery keeps Bob happy + retained
Module 5 (Content Distribution)
    ↓ Syntolabs promotes Bob's win → attracts more Bobs
    ↓ More Bobs enter Module 1
```

---

## Timeline Summary

| Day | Event | Module |
|-----|-------|--------|
| 0 | Cold email sent to Bob | 1 |
| 3 | Step 2 follow-up | 1 |
| 5 | Bob replies → BOOKING_INTENT | 1 |
| 5 | Reply sent + CRM task created | 1 |
| 7 | Discovery call + notes submitted | 2 |
| 7 | Proposal generated + sent | 2 |
| 9, 12, 17 | Post-proposal follow-ups | 2 |
| 19 | Bob closes | 2 |
| 40 | Bob's first win confirmed | 3 |
| 40 | Testimonial collected + formatted | 3 |
| 41 | 10 content formats generated | 3 |
| 45 | Weekly reports activated | 4 |
| 47 | First weekly report delivered | 4 |
| 50 | Content distributed across channels | 5 |

---

## What Bob Got

| Module | What Bob Got | Time Saved |
|--------|-------------|-------------|
| 1 | Outbound engine running, leads coming in | ~8 hrs/mo |
| 2 | Proposals in 10 min, not 3 days | ~10 hrs/mo |
| 3 | Testimonial collected, 10 formats ready | ~4 hrs/mo |
| 4 | Weekly reports auto-delivered | ~4 hrs/mo |
| 5 | Content promoting his win on every channel | ~3 hrs/mo |
| **Total** | | **~29 hrs/mo** |

Rhigden's guarantee: 15 hours/month back, or 30-day full refund. Bob got 29.
