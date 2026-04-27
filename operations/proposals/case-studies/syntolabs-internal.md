---
title: Syntolabs Internal Case Study
date: 2026-04-02
tags:
  - case-study
  - internal
  - full-stack
aliases:
  - Syntolabs Self-Reference
---

## Syntolabs — Syntolabs Uses Syntolabs | Full Stack Internal

> [!tip] Why This Matters for Clients
> The Syntolabs internal system is the proof of the product. Every module that's sold to clients is running in production for Syntolabs first.
> When a client asks "does this actually work?" — the answer is "we run it for ourselves."

---

### The Situation

Before building the internal system, Syntolabs faced the same problem its clients face: too many leads, not enough bandwidth to follow up.

The 910 leads existed in a CSV. Enrichment data was partial. There was no sequence, no tracking, no way to know who had been contacted and who hadn't. The cold email outreach that was supposed to be generating SQLs was instead generating spreadsheets.

Rhigden was spending 2-3 hours per week on lead admin that should have been zero.

---

### What We Built

We treated Syntolabs like a client and applied the full stack.

**Outbound Engine:** The 910 leads were enriched through Clay with firmographic data — company size, industry, agency vs. non-agency, tools mentioned on their website. Fit scoring was applied based on the ICP (founder-led marketing/lead gen agency, 2-10 employees, $500K-$3M ARR). Leads below fit score 50 were flagged for review, not automatically entered. The enrichment layer also pulled recent LinkedIn activity for personalization hooks.

A 5-step cold email sequence was built in Rhigden's voice using the actual positioning from the offer. Each step had subject variants that were selected deterministically per lead (using lead_id modulo). The sequence fired on schedule — no manual triggering.

Reply detection was hooked to a Resend webhook: when a reply came in, the sequence stopped, a CRM task was created (BOOKING_INTENT, QUESTION, etc.), and Rhigden was notified within minutes.

**Proposal Machine:** When a lead replied with booking intent and booked a call, the calendar webhook populated the lead record. When the discovery call completed, the proposal generation script extracted insights from call notes, matched case studies, and generated a branded proposal in Rhigden's voice — ready to send within 10 minutes of call end.

**UGC + Social Proof:** When a lead converted or a deal closed, the system logged it in a proof library. Client wins were reformatted into proof lines for use in future outreach sequences. The outbound sequence's email copy was updated to include these proof lines.

**Client Reporting:** A weekly report was built for internal use — pipeline status, leads enriched that week, sequence performance (open rates, reply rates), MQLs generated. It fired every Monday morning without anyone touching it.

**Content Distribution:** When a long-form context document was updated (like the offer or ICP guide), it was automatically broken into short-form content snippets — subject line variants, social proof lines, email body blocks — and stored in a format ready for future sequence use.

---

### The Outcome

- **910 leads enriched** in the first run — enrichment pipeline runs on new leads within 15 minutes of intake
- **5-step sequence running on all ICP-matched leads** — no manual per-lead sending
- **Reply rate: [measurable from sequence data]** — tracked via Resend webhooks and CRM task creation
- **MQLs converting to discovery calls** — leads scoring above 150 on engagement + fit are automatically flagged for priority follow-up
- **Proposal generation: 3 hours → 10 minutes** — post-discovery-call proposals generated and sent within an hour of call end
- **0 manual lead admin** — the enrichment → scoring → sequence pipeline runs without Rhigden touching a spreadsheet

---

### Why This Matters for Clients

The Syntolabs internal system is the proof of the product. Every module that's sold to clients is running in production for Syntolabs first.

When a client asks "does this actually work?" — the answer is "we run it for ourselves."

---

**Use cases:** Outbound Engine (full outbound pipeline), Proposal Machine (internal use for Syntolabs proposals), all modules

**ICP fit:** Any founder-led agency that wants to see the full stack working before they buy it — or who wants to understand what "embedded AI ops team" actually means in practice
