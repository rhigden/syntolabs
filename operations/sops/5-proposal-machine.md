---
title: Proposal Machine
date: 2026-04-02
tags:
  - sops
  - proposal
  - sales
aliases:
  - Proposal SOP
---

# 5. Proposal Machine

_Turn a 30-minute discovery call into a sent proposal in under 10 minutes._

---

## Big Picture

```
DISCOVERY CALL ENDS
        ↓
  CAPTURE NOTES
  (pain points, budget, timeline — their words)
        ↓
  MAP PAINS → MODULES
  (which Syntolabs module fixes which problem)
        ↓
  MATCH PROOF POINTS
  (case studies, metrics, testimonials from the library)
        ↓
  FILL PROPOSAL TEMPLATE
  (personalize opening, drop in modules + pricing)
        ↓
  REVIEW + SEND
  (pre-send checklist, in their inbox within 1 hour)
        ↓
  FOLLOW UP
  (48hr auto-check, then monthly warm touch only)
```

---

## Who's Doing What

| Roberto handles | You handle |
|-----------------|------------|
| Pre-populates the proposal template with client name + date | Taking notes during the discovery call |
| Pulls matching proof points from the proof library | Asking the right questions and capturing pain points |
| Maps stated pains to the correct modules | Reviewing and personalizing the final proposal |
| Fills in pricing tables automatically | Making the judgment call on which modules to propose |
| Tracks follow-up timing and creates CRM tasks | Sending the proposal and handling the reply |
| Sends the 48-hour follow-up if no reply | Deciding when to stop following up |

---

## Step-by-Step Procedure

### Step 1 — Capture Notes During the Call

1. Fill in the note form: company name, founder name, date.
2. Write down their top 3 pain points as they describe them — use their words, not yours.
3. If they're vague, ask: "If we could fix one thing next week, what would it be?"
4. Before wrapping up, confirm: "Would it be useful if I put together a proposal based on what we discussed?"
5. Fill in: timeline, budget range, who makes the decision, any competitors they mentioned, and which proof points they responded to.
6. Within 5 minutes of hanging up: review your notes. If they said yes to a proposal, go straight to Step 2.

### Step 2 — Map Their Pain to the Right Modules (2 min)

1. Look at the 3 pain points you captured. For each one, ask: which module solves this?
2. Use this mapping:

   | Pain they described | Module |
   |---------------------|--------|
   | Leads going cold, no outbound | Outbound Engine |
   | Proposals take forever | Proposal Machine |
   | No case studies, no social proof | UGC + Social Proof |
   | Reporting eats Fridays | Client Reporting |
   | No content, can't stay consistent | Content Distribution |

3. Decide what to propose: 1 pain = 1 module. 2 pains = 2 modules. 3+ pains = propose the top 2, note the rest as "phase 2."
4. Pull pricing:

   | Module | Build | Monthly |
   |--------|-------|---------|
   | Outbound Engine | $2,500 | $1,500/mo |
   | Proposal Machine | $2,000 | $1,000/mo |
   | UGC + Social Proof | $1,500 | $800/mo |
   | Client Reporting | $1,500 | $800/mo |
   | Content Distribution | $1,500 | $800/mo |
   | Full Stack (all 5) | $8,500 | $3,500/mo |

5. Include the 48-hour delivery guarantee and the 30-day full refund if it doesn't save 15+ hours/month.

### Step 3 — Match Proof Points (2 min)

1. Think about what mattered most to them: speed ("how fast?"), results ("what happened?"), or price ("is it worth it?").
2. Pick the most relevant proof point for each module you're proposing.
3. If no specific case study exists, use the pre-written generic proof lines — they're in the proof library.
4. Never make up a result. Use generic proof or leave it out.

### Step 4 — Fill In the Proposal Template (3 min)

1. Open the proposal template. Fill in: company name, founder name, and one specific thing they said on the call.
2. Drop in the pre-written module descriptions (copy-paste from the template library).
3. Add the matched proof point for each module.
4. Fill in the pricing table.
5. Personalize the opening sentence with something verbatim from the call — their exact words.

### Step 5 — Review, Personalize, Send (3 min)

1. Run through the pre-send checklist:
   - Company name correct everywhere?
   - Founder name spelled right?
   - Pain described in their language, not ours?
   - Module names match what was discussed?
   - Proof points are relevant to their situation?
   - No competitor names anywhere in the document?
   - Pricing is accurate?
   - Cal.com booking link included?
   - Subject line includes their company name?
2. Send to the founder's email (same one they booked with).
3. BCC yourself for your records.
4. Get it sent within 1 hour of the call ending.

### After Sending

1. Update the CRM: set `proposal_sent_at`, `proposed_modules`, `proposed_build_total`, `proposed_mrr`, `pipeline_stage = Proposal`, `follow_up_at = 48 hours from now`.
2. No reply after 48 hours — Roberto sends one follow-up automatically.
3. No reply after the follow-up — switch to monthly warm touch only.

---

## Quick Reference

```
emailbud lead <id>                    # Pull up lead details before the call
emailbud status                       # Check pipeline before prepping proposals
emailbud run proposal-followup        # Manually trigger the follow-up cadence

TIMING:
  Proposal out        → within 1 hour of call
  First follow-up     → 48 hours (Roberto sends automatically)
  No reply after that → monthly warm touch only

RULE: Pricing is fixed. Never discount. Flex on payment terms only.
```

---

## What If Something Goes Wrong

| Situation | What to do |
|-----------|------------|
| Forgot to take notes during the call | Write what you remember immediately — don't wait, it only gets worse |
| Call went off-topic and you didn't get pain points | Ask: "What's the biggest operational problem you're trying to solve?" |
| They need to think about it | Set a follow-up in 5 business days. Send a summary email now — keep the momentum |
| Pain doesn't map to any module | Default to Outbound Engine. If it truly doesn't fit, don't force a proposal |
| They have 5 problems but can only afford 1 module | Propose their #1 pain only. Note the rest as phase 2 |
| No proof point exists for a module | Use the generic proof line. Never invent a result |
| They want a competitor comparison | Don't name competitors. Explain our approach: "Unlike most AI agencies, we..." |
| Sent wrong pricing | Send a corrected v2 immediately with a note. Update CRM with `proposal_version = v2` |
| Sent to the wrong email | Resend to the correct address. Note it in CRM |
| Proposal went to spam | Ask them to add you to contacts, then resend with a note |
| "Not interested" after seeing the proposal | Close the loss in CRM. No follow-up. Respect the no |
| "Not the right time" | Set a reminder for 30 days. Do not push |

---

## Key Decisions

1. **Which modules to propose** — Match to their stated pain, not what would be the biggest deal. One module that solves their #1 problem beats three they didn't ask for.
2. **When to propose full stack vs. single module** — Only propose full stack if they described 3+ distinct pains AND have the budget. Default to starting small.
3. **How to handle "no budget" answers** — Don't push for a number. Propose the module that fits their pain, show the price, and let the proposal do the work.
4. **When to stop following up** — One follow-up at 48 hours. If silence continues, monthly warm touch. "Not interested" = stop completely.
5. **What to do when the call was too short** — Under 15 minutes means you don't have enough to write a good proposal. Schedule a 15-minute follow-up before generating anything.

---

## Pricing Reference

| Module | One-Time Build | Monthly Retainer |
|--------|---------------|-----------------|
| Outbound Engine | $2,500 | $1,500/mo |
| Proposal Machine | $2,000 | $1,000/mo |
| UGC + Social Proof | $1,500 | $800/mo |
| Client Reporting | $1,500 | $800/mo |
| Content Distribution | $1,500 | $800/mo |
| **Full Stack (all 5)** | **$8,500** | **$3,500/mo** |

**Guarantee:** 30-day full refund if it doesn't save 15+ hours/month. No questions asked.

**Delivery:** 48 hours from signed agreement to live system.
