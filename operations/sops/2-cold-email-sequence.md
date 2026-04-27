---
title: Cold Email Sequence SOP
date: 2026-04-02
tags:
  - sops
  - cold-email
  - outbound
  - email-sequence
aliases:
  - Cold Email Sequence
  - Email Sequence
  - SOP 2
---

# 2. Cold Email Sequence

_Send a 4-email sequence over 14 days to qualified leads. Stop the moment someone replies._

---

## Big Picture

```
[Qualified Lead] → [Preview] → [Send Email 1] → [Wait] → [Send 2–4 on schedule]
                                      ↓                          ↓
                                 [Reply?] ──── Yes ────→ [Stop sequence → Reply Playbook]
                                      ↓ No
                                 [Bounce/Complaint?] ── Yes ──→ [Suppress permanently]
```

---

## Who's Doing What

| Roberto handles | You handle |
|---|---|
| Sends sequence emails on schedule (Tue/Thu, timezone-optimized) | Reviews previews before the first batch of any new cohort |
| Stops the sequence instantly when someone replies | Writes and approves personalization copy |
| Classifies replies and sends AI responses | Makes judgment calls on edge-case replies |
| Handles bounces and complaints via webhook | Monitors deliverability (open rates, bounce rates) |
| Tracks opens, clicks, and engagement scores | Decides when to adjust subject lines or copy |
| Logs everything to CRM | Reviews weekly metrics and A/B test results |

---

## Step-by-Step Procedure

### Step 1 — Check Entry Requirements

Before any lead enters the sequence, confirm these hard gates:

- `enriched_success = "true"` — lead has been enriched
- `fit_score >= 30` — meets minimum ICP threshold
- Not suppressed, bounced, or complained
- `email_sequence_step = 0` — hasn't been emailed yet

If any gate fails, the lead does not enter. Roberto enforces these automatically.

### Step 2 — Preview Before Sending

1. Run `emailbud status` to see the pipeline and confirm system health.
2. Run `emailbud run send-drip --preview` to see which leads are due.
3. For each lead in the preview: verify step number, subject line, personalization, and ICP match.
4. If anything looks off, investigate before the next send window.

### Step 3 — Sending Happens Automatically

Roberto sends emails on this schedule:

| Window | Time | Days |
|---|---|---|
| US Morning | 10am EDT | Tue, Thu |
| US Afternoon | 3pm EDT | Tue, Thu |
| Europe | 8am GMT | Tue, Thu |

You don't need to trigger sends manually — the cron jobs handle it. Your job is to make sure the data is clean and the previews look right.

### Step 4 — The 4-Email Sequence

| Step | Day | What it does | CTA |
|---|---|---|---|
| Email 1 | Day 0 | Trigger hook — names something specific about their business | "Curious whether that's a gap you're trying to close?" |
| Email 2 | Day 3 | Industry data reframe — 63% stat, 21x conversion lift | "Worth a look?" |
| Email 3 | Day 7 | Free Lead Response Audit offer — 20 min, no pitch | "Want to grab a slot?" + two specific times |
| Email 4 | Day 14 | Breakup — respectful close, no ask, door stays open | None — that's the point |

Each email stands alone. Don't assume the prospect read the previous one.

### Step 5 — What Happens When Someone Replies

The sequence stops immediately. Roberto classifies the reply and takes the right action (see SOP 3 — Reply Playbook). You get a CRM task if your input is needed.

### Step 6 — What Happens on Bounces and Complaints

| Event | What Roberto does |
|---|---|
| Hard bounce | Sets `status = bounced`, stops sequence permanently, never retries |
| Soft bounce | Doesn't advance the step, retries after 7 days. If it bounces again → treated as hard bounce |
| Complaint | Hard stop, adds to Resend suppression list. Never retries. (This is a legal requirement.) |
| Unsubscribe | Same as complaint — permanent removal |

---

## Quick Reference

```
emailbud status                          # Pipeline dashboard + system health
emailbud run send-drip --preview         # Preview which leads are due
emailbud leads                           # Paginated lead list
emailbud lead <id>                       # Inspect one lead + sequence timeline
emailbud run send-drip                   # Trigger a manual send (rarely needed)
```

---

## What If Something Goes Wrong

| Situation | What to do |
|---|---|
| No leads are due but you expected some | Check `last_email_sent_at` — the delay between steps probably hasn't passed yet |
| Wrong step showing for a lead | Check `email_sequence_step` and `last_email_sent_at` in the CSV |
| Lead replied but the sequence didn't stop | Run `emailbud lead <id>` to check status. If still active, Roberto's reply handler will catch it on the next 10-minute poll |
| Soft bounce | Wait 7 days, verify the domain, retry. If it bounces again → hard bounce |
| Lead's email domain changed | Find the new email, update the CSV, resume at the same step. If you can't find it → hard stop |
| DRY_RUN is accidentally True | Nothing was sent — that's actually the safe outcome. Flip it in `.env` and re-run |
| `last_email_sent_at` is missing or garbled | Do not send. Investigate the data issue first. |
| Open rate drops below 20% | Check subject lines, sender reputation, and whether leads are ICP-fit. Consider pausing and diagnosing. |

---

## Key Decisions

1. **When to pause the sequence for a cohort** — If bounce rates spike or open rates crash, pause sends and diagnose before continuing. Roberto won't catch reputation damage on his own.
2. **Subject line A/B tests** — Run with at least 50 contacts per variant, wait 14 days before declaring a winner. Don't test more than 2 variants at once.
3. **Personalization quality** — Email 1 needs a real observation about their business (paid ads, client vertical). Without it, the email reads like a blast. If you can't find a signal, skip that lead.
4. **Email 3 — the audit offer** — This is the first time you ask for their time. If you don't have a specific signal to reference, don't send Email 3 — skip straight to Email 4.
5. **When to override Roberto** — If a lead replies with something ambiguous that Roberto classified as UNCLEAR, check the CRM task and make the call yourself.

---

## Technical Reference

| Item | Value |
|---|---|
| Sequence length | 4 emails over 14 days |
| Send days | Tuesday and Thursday only |
| Send windows | 7:30–9am or 4–5:30pm prospect local time |
| Daily cap | 100 emails/day max (warm domain) |
| Entry gate | `enriched_success = "true"` AND `fit_score >= 30` |
| Exit conditions | Reply, bounce, complaint, unsubscribe, or meeting booked |
| Threading | Custom `Message-ID` header: `<drip-{lead_id}-{step}@syntolabs.xyz>` |
| Idempotency | Key = `step-N/lead-ID` — safe to re-run after a crash |
| Reply handler | Polls every 10 minutes (`emailbud run reply-handler`) |
| DRY_RUN | Defaults to True. Only set False in `.env` when ready to send. |
| Subject line A/B | Rotate 50/50 across cohort, track opens 14 days before picking winner |
| Target benchmarks | >30% open rate, >5% reply rate |
