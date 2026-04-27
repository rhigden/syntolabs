---
title: Phase 1 Plan
date: 2026-04-02
tags:
  - phase-1
  - strategy
  - launch-plan
aliases:
  - Land First Client Plan
---

# Phase 1 Plan — Land the First Paying Client

> [!tip] Goal: One paying client on [[Outbound Engine]]. One real case study with numbers. One testimonial on company letterhead. Three warm introductions to other agency founders.

**Timeline:** 8 weeks
**Status:** In progress (April 2026)

---

## week 1–2: foundation

Get the infrastructure right before sending anything.

### technical fixes
- [x] Fix reply_handler cron — verify it's classifying and routing replies correctly
- [x] Fix stale_check cron — verify it's detecting and flagging cold leads on schedule
- [x] Fix nurture_cold_leads cron — verify re-entry logic fires for cold leads
- [x] Test end-to-end: lead enters → enriched → sequence starts → reply detected → sequence stops

### landing page updates
- [x] Implement new landing page copy rewrite (see `context/website/copy.md`)
- [x] Add founder section with Rhigden's name, real photo, and honest bio — agency founders buy from people, not brands
- [x] Update hero headline to lead response gap narrative (47-hour stat, 78% first-responder, < 60 second response)
- [x] Add two-tier pricing: The Build ($2,500) and Build + Run ($2,500 + $1,500/mo) — transparent, no "contact for pricing"
- [x] Add 30-day guarantee as its own visual block — not buried in bullet points
- [x] Add stat callout block with sourced industry data (47 hrs, 21x, 78%, < 60 sec)
- [x] Cut booking form from 9 fields to 4 (name, email, company website, optional pain question)
- [x] Add FAQ section addressing: no clients yet, chatbot comparison, monthly cost, CRM compatibility, setup time, cancellation
- [x] Remove "MOST POPULAR" badge — replace with "Who it's for" copy
- [x] Remove fabricated metrics ("10,000+ hours saved") — use guarantee as credibility signal instead
- [x] Update meta tags: page title, meta description, OG title/description for social sharing

### sequence
- [x] Rewrite email sequence — single module focus (Outbound Engine only)
- [x] Upgrade to 4-email sequence v3.0 (see `context/ops/sequences.md`) — trigger hook, data reframe, free audit offer, breakup
- [x] Load new 4-email sequence into emailbud (replaces old 5-email sequence)
- [x] Test with DRY_RUN on 5 leads before going live
- [x] Verify entry gate: `enriched_success = true` AND `fit_score >= 30`

### audit doc preparation
- [x] Prepare 3 "Lead Response Audit" 2-page docs for real prospects
  - Format: their estimated response time → what 47 seconds looks like → what the gap costs at their deal size → one CTA
  - Research response time by testing their contact form or checking public signals
  - Screenshot evidence included

### sales enablement
- [ ] Review and internalize objection handling doc (see `context/business/sales-enablement.md`)
- [ ] Practice discovery call script structure — Opening (2 min), Discovery (15 min), Math (5 min), Solution (5 min), Close (3 min)
- [ ] Prepare one-pager PDF leave-behind for post-call follow-up
- [ ] Set up ROI Calculator for live use during discovery calls
- [ ] Know buyer persona card cold — goals, pains, objections, buying process

### linkedin playbook
- [ ] Update LinkedIn profile — headline, About section, Featured section, Experience (see `context/marketing/linkedin-playbook.md`)
- [ ] Record Loom demo of Outbound Engine responding to a lead in < 60 seconds — pin to Featured
- [ ] Create Calendly/Typeform page for Free Lead Response Audit — pin to Featured
- [ ] Begin posting LinkedIn content — start with Post 1 (lead response data), then Post 4 (build in public)
- [ ] Set up multi-channel sequence: LinkedIn connection requests 1–2 days before cold email Day 0

### community research
- [ ] Identify 10 agency founders in communities:
  - Reddit: r/marketing, r/digital_marketing, r/agency
  - Facebook: agency founder groups
  - Slack: agency operator communities
- [ ] Note what they're actually complaining about — exact language, exact problems
- [ ] Use their language in outreach copy

---

## week 3–4: outreach + community

Start sending. Start showing up. Start conversations.

### email outreach
- [ ] Send new sequence to first 100 leads (20/day, Tue–Fri)
- [ ] Every email personalized — no sends that read like a blast
- [ ] Monitor open rates and reply rates daily
- [ ] Flag any leads who open 3+ times without replying — prep a custom audit doc for them

### community
- [ ] Post 3x/week in agency communities — not pitching
  - Answer questions about lead response, follow-up systems, outbound
  - Share a number when relevant (2.7hr industry avg, 47 seconds)
  - No Syntolabs links unless directly asked
- [ ] Track which topics get the most engagement — adjust outreach angles accordingly

### partnership outreach
- [ ] DM 5 consultants/coaches who serve agencies this week
  - Lead with the problem, not the pitch
  - Ask if their clients deal with slow lead response before mentioning the 60/40 split
- [ ] Follow up any responses within 24 hours

### free audit delivery
- [ ] Deliver 3 free Lead Response Audits to prospects who engage (open 3+ times, reply with questions)
- [ ] Send the 2-page doc unprompted — "I checked your response time, here's what I found"

---

## week 5–6: close + document

Convert the most engaged prospect into the first client.

### the offer
- [ ] Identify the most engaged prospect (replies, open rates, audit doc sent)
- [ ] Offer ONE free Outbound Engine build — conditions:
  - Detailed written testimonial upon seeing results
  - Permission to use as a case study (with real numbers)
  - 3 introductions to other agency founders they know
- [ ] Get conditions agreed in writing (email is fine) before starting the build

### the build
- [ ] Build Outbound Engine for the client in 48 hours
- [ ] Deliver working system — test with their actual leads before handoff
- [ ] Set up response time tracking so we have before/after data

### documentation
- [ ] Screenshot: their lead response time before the build
- [ ] Screenshot: their lead response time after the build (target: under 60 seconds)
- [ ] Document: number of leads recovered in first 2 weeks
- [ ] Document: any deals sourced or advanced through the system
- [ ] Get testimonial on company letterhead — specific numbers, not generic praise
- [ ] Get permission to use their company name in the case study

---

## week 7–8: scale with proof

Now we have something to sell with.

### update proof
- [ ] Add real case study to landing page — before/after numbers, client name (if permitted), testimonial
- [ ] Update email Step 2 — replace internal Syntolabs story with client story (keep Syntolabs story as secondary)
> [!note] Update avatar.md and syntolabs.md with real case study details

### start charging
- [ ] Price: $2,500 build + $1,500/month for Outbound Engine
- [ ] Guarantee still in place: 30-day full refund if no results
- [ ] First paid conversation comes from the 3 warm introductions

### warm outreach
- [ ] Reach out to 3 introductions from first client — personal message, reference the shared connection
- [ ] These are not cold leads — treat them differently. Short message, reference the case study, ask one question.

### upsell
- [ ] If first client's Outbound Engine is working, open conversation about Proposal Machine (Module 2)
- [ ] Don't pitch — ask: "What happens after a lead replies? How long does it take you to send a proposal?"
- [ ] If it's more than 30 minutes, show them the Module 2 build

---

## metrics to track

| Metric | Weekly target |
|--------|--------------|
| Lead response audit docs prepared | 15 |
| Audit docs delivered to prospects | 3–5 |
| Community posts/comments | 15 |
| Partnership DMs sent | 5 |
| Email replies received | 2–3 |
| Discovery calls booked | 1 |
| Proposals sent | 1 |
| Revenue | $0 until Week 7 |

---

## exit criteria for phase 1

All four required before moving to Phase 2 (paid acquisition, second client):

- [ ] 1 paying client on Outbound Engine ($2,500 build + $1,500/mo)
- [ ] 1 real case study with before/after response time numbers
- [ ] 1 testimonial on company letterhead with specific results
- [ ] 3+ warm introductions to other agency founders

---

## what phase 2 looks like

Once exit criteria are met:
- Charge full price ($2,500 + $1,500/mo) to new clients
- Use case study as the primary proof in Step 2 of sequence
- Start upselling Client 1 to Proposal Machine
- Scale email volume back up (from 20/day to 30/day) with real proof
- Begin paid partnership conversations (agency mastermind sponsors, etc.)

---

## appendix: 7-day first-client paths

*Reference: [[agency-launch-playbook.md]] — alternative entry if starting from zero with no existing pipeline.*

The playbook covers three paths depending on starting situation:

| Path | Best For |
|------|----------|
| **Dream 100** (Cold Outreach) | Specific niche + patience |
| **Upwork** | $300-500 budget + no network |
| **Warm Network** | Existing contacts + no portfolio |

These paths are a shortcut to the same destination — one paying client — and can run in parallel with (or instead of) the Week 1–2 foundation steps above if speed is the priority.
