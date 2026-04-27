---
title: Reply Playbook
date: 2026-04-02
tags:
  - sops
  - reply-handling
  - crm
aliases:
  - Reply Handler SOP
---

# 3. Reply Playbook

_When someone replies to an outbound email, classify it and take the right action — fast._

---

## Big Picture

```
[Reply lands] → [Roberto classifies it] → [AI reply sent] → [CRM task created if needed] → [You act on it]
                        ↓
              ┌─────────┴──────────┐
              ↓                    ↓
        [Automated]          [Needs you]
   (close, OOO, auto-reply)  (booking, question, referral)
```

---

## Who's Doing What

| Roberto handles | You handle |
|---|---|
| Detects every reply within 10 minutes (via webhook + polling) | Booking intent — confirm the meeting, prep for the call |
| Classifies the reply into one of 8 categories | Questions — answer personally if Roberto's AI reply needs follow-up |
| Sends an AI reply threaded under their last email | Edge cases Roberto flagged as UNCLEAR |
| Includes the Calendly link when booking intent is detected | Referrals — decide whether to pursue the new contact |
| Creates a CRM task for anything that needs your input | "Too expensive" or negotiation replies |
| Closes NOT INTERESTED leads and stops all emails | Hostile or unusual replies |
| Logs every reply and action to the CRM | Reviews the weekly Reply Intelligence Digest |
| Notes OOO return dates and follows up automatically | |

---

## Step-by-Step Procedure

### Step 1 — Roberto Triages the Reply

Every 10 minutes, Roberto checks for new replies. He classifies each one using this decision tree (first match wins):

| # | Check | Category |
|---|---|---|
| 1 | OOO keywords ("out of office", "away until") | OUT_OF_OFFICE |
| 2 | Unsubscribe header | Suppressed — no reply |
| 3 | Negative keywords ("not interested", "stop", "remove") | NOT_INTERESTED |
| 4 | Booking keywords ("call", "talk", "schedule", "book") + not negative | BOOKING_INTENT |
| 5 | Referral keywords ("colleague", "point you to") | REFERRAL |
| 6 | Wrong person keywords ("I left", "no longer at") | WRONG_PERSON |
| 7 | Auto-reply pattern (short "thanks", "received", "cheers") | AUTO_REPLY |
| 8 | Default — none of the above | UNCLEAR |

### Step 2 — Roberto Acts

| Category | What Roberto does | What you need to do |
|---|---|---|
| **BOOKING_INTENT** | Sends AI reply with Calendly link. Creates urgent CRM task (2hr SLA). | Confirm the booking. Prep for the call. |
| **QUESTION** | Sends AI reply. Creates normal CRM task (4hr SLA). | Review Roberto's reply. Follow up if needed. |
| **NOT_INTERESTED** | Sends a short close ("Understood — I'll stop"). Sets `closed_lost`. Stops all emails. | Nothing — it's handled. Check the loss reason if you want to learn from it. |
| **OUT_OF_OFFICE** | Notes return date. Pauses the sequence. Sends a check-in 1 day after they're back. | Nothing unless the OOO is unusual (e.g., medical leave — be extra gentle on follow-up). |
| **REFERRAL** | Thanks them. Asks for the colleague's email. Creates follow-up task. | Create the new lead, run enrichment, enter sequence at Step 1. |
| **WRONG_PERSON** | Asks for the right contact. | If they give a name → update CSV, resume. If not → mark `closed_lost`. |
| **AUTO_REPLY** | Skips — no reply needed. | Nothing unless there's a human signal (positive emoji, click) → then one brief follow-up. |
| **UNCLEAR** | Sends a warm check-in reply. Creates CRM task. | Read the original reply. Make the call on what they actually want. |

### Step 3 — You Act on CRM Tasks

Your task inbox shows every reply that needs attention:

| Task type | Priority | SLA | What to do |
|---|---|---|---|
| BOOKING_INTENT | Urgent | 2 hours | Confirm the meeting, send calendar invite, prep audit brief |
| QUESTION | Normal | 4 hours | Answer directly (2–3 sentences). Leave the door open. Don't advance the pipeline. |
| REFERRAL | Normal | 4 hours | Thank the original lead. Create new lead in CSV. Run enrichment. |
| UNCLEAR | Normal | 4 hours | Read the reply. Decide: is this a booking, a question, or a brush-off? Act accordingly. |

### Step 4 — Follow Up

- **BOOKING_INTENT** — If no booking confirmation in 48 hours, send one follow-up.
- **QUESTION** — Wait for their next signal. Don't chase.
- **OOO** — Roberto handles the return-date follow-up. Check in if they're silent 7 days after return.

---

## Quick Reference

```
emailbud run reply-handler              # Manually trigger reply check
emailbud lead <id>                      # See full lead card + conversation history
emailbud status                         # Pipeline overview + open CRM tasks
emailbud run ooo-followup               # Manually trigger OOO follow-ups
emailbud run stale-check                # Flag leads that have gone quiet
```

---

## What If Something Goes Wrong

| Situation | What to do |
|---|---|
| Reply came in but status didn't update | Roberto's next 10-minute poll will catch it. If it's still stuck, check the webhook log. |
| Reply didn't thread (showed up as a new conversation) | Check `In-Reply-To` and `References` headers. Roberto uses the lead's `message_id` from the CSV. |
| Multiple replies from the same lead | Treat the most recent as authoritative. Don't repeat the same response. |
| Calendly webhook didn't fire after booking | Manually set `audit_booked_at` and `pipeline_stage = SQL` in the CSV. |
| Lead said "too expensive" | Probe: "Is it the one-time build or the monthly? Or just not the right fit right now?" |
| Reply is hostile or abusive | Do not reply. Mark `closed_lost`, `loss_reason = hostile`. Move on. |
| Reply is in another language | Use a translator. Route to the correct category. Reply in English unless you're confident in their language. |
| OOO return date passed with no reply | Roberto sends a check-in. If still silent at 7 days, log it and move on. |
| Lead isn't ICP after all | Thank them, close cleanly. Do not pitch modules. |
| Roberto classified something wrong | Override via the CRM task. Roberto logs disagreements for review. |

---

## Key Decisions

1. **Booking intent vs. casual interest** — "Let's chat" is booking intent. "Sounds interesting" is not. When in doubt, send the Calendly link anyway — worst case they ignore it.
2. **When to reply personally vs. let Roberto's AI reply stand** — Roberto's replies are solid for straightforward cases. If the lead asked something specific about pricing, their tech stack, or a custom use case, reply yourself.
3. **How to handle "not now" replies** — These aren't NOT_INTERESTED. They're timing objections. Roberto classifies them as UNCLEAR. Your call: warm follow-up in 30 days, or let them go.
4. **Referrals — worth pursuing or not?** — If the referred contact is at an ICP company, absolutely. If it's a personal favor redirect, thank them and move on.
5. **The "too expensive" conversation** — Don't discount. Reframe value: one recovered deal pays for 3 months. Offer the free audit as a lower commitment entry point.

---

## Technical Reference

| Item | Value |
|---|---|
| Reply handler frequency | Every 10 minutes (`emailbud run reply-handler`) |
| Classification method | AI classification with 8 categories (first-match) |
| AI reply source | Prompt loaded from `operations/context/sdrprompt.md` |
| Threading | `In-Reply-To` = lead's SMTP `message_id`; `References` = full chain |
| CRM task file | `email_bud/data/crm_tasks.json` (locked with `LOCK_EX`) |
| Fallback agent | UNCLEAR replies get a second-pass AI classification |
| Disagreement log | `ops/sops/3-reply-playbook/fallback_disagreements.jsonl` |
| Reply digest | Weekly — `ops/sops/3-reply-playbook/reply-intelligence-digest.md` |
| OOO follow-up | Daily 5am EDT (`emailbud run ooo-followup`) |
| Stale check | Daily 5am EDT (`emailbud run stale-check`) |
| Safety net | Webhook replay daily at 2am EDT — nothing gets lost |
