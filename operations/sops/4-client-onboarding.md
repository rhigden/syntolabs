---
title: Client Onboarding
date: 2026-04-02
tags:
  - sops
  - onboarding
  - client-setup
aliases:
  - Client Setup SOP
---

# 4. Client Onboarding

_Turn a booked Lead Response Audit into a live, deployed client — within 48 hours of signing._

---

## Big Picture

```
[Audit Booked] → [Discovery Call] → [Proposal Sent] → [Contract Signed] → [48hr Setup Sprint] → [Live + Weekly Reviews]
```

---

## Who's Doing What

| Roberto handles | You handle |
|---|---|
| Detects booking intent and creates CRM task | Runs the Lead Response Audit call |
| Generates pre-call audit brief from lead data | Listens, diagnoses, and connects pain to modules |
| Logs audit details to CRM | Sends the proposal (same day as the call) |
| Tracks proposal follow-ups on schedule | Closes the deal — contract, payment, kickoff |
| Sends automated check-ins post-deployment | Runs the 48-hour setup sprint |
| Delivers weekly automated reports | Conducts weekly and monthly reviews |
| Monitors client health signals | Makes expansion and upsell decisions |

---

## Step-by-Step Procedure

### Phase 1 — The Lead Response Audit

This is a 20–30 minute discovery call. It's a diagnosis, not a pitch.

1. Before the call, review the CRM record: lead source, enrichment data, prior emails, reply history.
2. Open with: _"Walk me through how a client comes into your world — from first touch to signed contract. Where does it get messy?"_
3. Listen for the 5 leak points:
   - (a) Leads going cold → Outbound Engine
   - (b) Proposals taking forever → Proposal Machine
   - (c) No social proof → UGC + Social Proof
   - (d) Reporting eating time → Client Reporting
   - (e) No outbound at all → Outbound Engine
4. Reflect back: _"So the main leaks are 1..., 2..., 3... Am I reading that right?"_
5. Only after they name the pain, connect it to 1–2 modules. Do not pitch all 5.
6. Close with: _"Here's how it works: [Module] for $[X] + $[Y]/mo. Deployed in 48 hours. 30-day full refund if it doesn't save 15+ hours/month. Next step is a proposal."_
7. Ask: _"When do you need to decide?"_ If they're ready → send the proposal within 1 hour.
8. Update the CRM: `audit_completed_at`, audit summary (top 3 leaks), proposed modules, decision timeline, `pipeline_stage = SQL`.

### Phase 2 — The Proposal

1. From the call, capture: client name, company, top 3 leaks, modules to propose, decision timeline, specific goals, current tools.
2. Generate the proposal with: module name, build fee, monthly fee, their specific pain points (in their words), what you'll build (3–4 bullets), 48-hour timeline, 30-day guarantee.
3. Review checklist before sending:
   - Client name and company correct?
   - Module names and pricing correct?
   - Pain points are specific to what they said (not generic)?
   - Guarantee mentioned?
4. Send same day as the audit call. Subject: _"Proposal for [Company] — [Module] Setup."_
5. If no reply in 48 hours → one follow-up. If they go dark after the second follow-up → warm nurture, no pressure.

### Phase 3 — Close the Deal

1. When they say yes, send the contract within 24 hours (PDF or DocuSign). Include: modules, build fee, monthly, payment terms, guarantee, timeline, scope.
2. Collect payment: 50% upfront, 50% at kickoff. Wire, ACH, or Stripe.
3. Within 24 hours of signing, send the kickoff scheduling email with a Calendly link.
4. Run the kickoff call (30 minutes):
   - Confirm modules and scope
   - Collect access credentials
   - Map their current workflow
   - Assign Syntolabs point of contact
   - Set the 48-hour deployment deadline
5. Access checklist by module:

| Module | What you need from the client |
|---|---|
| Outbound Engine | Email provider (Resend), CRM or lead CSV, Calendly link, ICP definition |
| Proposal Machine | Past proposals, discovery call format |
| UGC + Social Proof | Testimonial access, LinkedIn/website |
| Client Reporting | GA4, Meta Ads, LinkedIn Ads access |
| Content Distribution | Brand guidelines, existing content library |

6. If access isn't ready, the 48-hour clock pauses. Follow up daily until you have everything.
7. Update the CRM: `contract_signed_at`, `closed_won_at`, `proposal_value`.

### Phase 4 — The 48-Hour Setup Sprint

1. The clock starts when the kickoff call is done AND all required access is received.
2. Deployment order (if multiple modules):
   - Day 1–2: Outbound Engine (always first)
   - Day 2–3: Proposal Machine
   - Day 3–4: UGC + Social Proof
   - Day 4–5: Client Reporting
   - Day 5–6: Content Distribution
   - Single module = that module only, done in 48 hours.
3. Day 1 (Hours 0–24): Set up access, configure the module, run first tests.
4. Day 2 (Hours 24–48): First live run (small batch — 5–10 leads for Outbound Engine). Send go-live confirmation to the client.
5. Day 3: Send a check-in email within 72 hours of go-live.
   - If no reply in 24 hours → follow up.
   - If still silent at Day 5 → schedule a 15-minute walkthrough same day. Log exception.
6. If scope changes mid-build → stop. Send a revised proposal. New scope = new timeline and pricing.

### Phase 5 — Ongoing Operations

1. **Weekly rhythm:**
   - Monday: Review sends and outbound metrics
   - Wednesday: Check lead flow and scoring
   - Friday: Reports delivered (automated + team review)
2. **Monthly value review (30 min):** Review 30-day results. Confirm the 15-hour/month savings threshold.
   - If NOT met → fix it or process a full refund. No gray area.
   - If met → discuss expansion to the next module.
3. **Expansion order:** Outbound Engine → Proposal Machine → full stack → expand scope.
4. **Billing:** Monthly in advance. 7 days overdue → pause work. 14 days overdue → escalate.
5. **Offboarding (if they cancel):** 30-day notice required. Export data, final invoice, keep in CRM as past client.

---

## Quick Reference

```
emailbud status                          # Pipeline overview
emailbud lead <id>                       # Full client record
emailbud run send-drip --preview         # Preview outbound for a new client
emailbud run client-report-delivery      # Trigger a client report manually
emailbud run welcome-sequence            # Send post-close onboarding emails
```

---

## What If Something Goes Wrong

| Situation | What to do |
|---|---|
| Lead booked the audit but didn't show | Send a reschedule email within 2 hours |
| Call ran over 30 minutes | Let it run — the diagnosis matters more than the clock |
| Lead wants a proposal but you don't have enough info | Send what you have, note the gaps, schedule a 15-minute follow-up |
| Lead said "need to talk to my partner" | Ask when. Set a follow-up reminder. |
| Proposal scope differs from what you pitched on the call | Revise and confirm pricing before sending |
| Client wants to negotiate price | Pricing is fixed. Do not discount. Reframe the value. |
| Contract signed but payment is late | No deployment until paid. Pause clock. |
| Access not received by end of Day 1 | Pause the clock. Email client listing exactly what's missing. |
| Scope change mid-build | Stop. Send revised proposal. New scope = new timeline and pricing. |
| Day 3 check-in: no reply | Follow up. If still silent at Day 5 → schedule walkthrough, log exception. |
| Client says "haven't seen it work yet" | Schedule a 15-minute walkthrough same day. Don't wait for the monthly review. |
| Client wants to cancel before 30 days | Process refund per guarantee terms. No friction. |
| Resend or tool outage during setup | Notify client immediately with ETA. Document in exception log. |
| Client hasn't logged in for 2 weeks | Check in: "Just making sure everything's working on your end." |
| Client misses the monthly review | Reschedule once. If they go dark → watch for churn signals. |

---

## Key Decisions

1. **Which modules to propose** — Never pitch all 5. Start with Outbound Engine. Only add a second module if the audit call made it obvious.
2. **When to push for close vs. let them think** — If they said "I need to think about it," offer the free audit as a lower-commitment step. Don't chase.
3. **The 15-hour threshold at Day 30** — If you're close but not there, extend 2 weeks and optimize. If you're nowhere close, refund immediately. Protect the relationship.
4. **When to pause the clock** — Any time the client hasn't delivered access or responded to a blocker. The 48-hour promise is from kickoff + access, not from contract signature.
5. **Expansion timing** — Don't pitch the next module until the current one is clearly working. "Clearly working" means the client said so, not just that the metrics look good.

---

## Technical Reference

| Item | Value |
|---|---|
| Pricing — The Build | $2,500 one-time |
| Pricing — Build + Run | $2,500 + $1,500/mo |
| Guarantee | 30-day full refund if < 15 hrs/mo saved |
| Deployment SLA | 48 hours from kickoff + access received |
| Payment terms | 50% upfront, 50% at kickoff |
| Welcome sequence | `email_bud/cli/welcome_sequence.py` (3-email post-close onboarding) |
| Audit brief generator | `email_bud/cli/generate_audit_brief.py` |
| Client reporting setup | `email_bud/cli/client_reporting_setup.py` (4-step wizard) |
| Billing escalation | 7 days overdue → pause. 14 days → escalate. |
| Offboarding notice | 30 days required |
