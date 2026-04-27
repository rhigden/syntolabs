---
title: Email Sequence
date: 2026-04-02
tags:
  - email-sequence
  - cold-email
  - outbound
  - sequence
aliases:
  - Outbound Email Sequence
  - Cold Email Sequence
  - 4-Step Sequence
---

# Outbound Email Sequence

**Last updated:** 2026-04-02 (v3.0.0)
**Targeting:** Marketing agencies, lead gen firms, B2B service companies (2–15 employees)
**Sequence:** 4 emails over 14 days
**From:** Rhigden at Syntolabs
**Entry gate:** `enriched_success = true` AND `fit_score >= 30`
**Focus:** ONE problem — leads going cold / slow response time. ONE fix — [[Outbound Engine]].

**Quality gate rationale:** Low-fit contacts waste send volume and damage domain reputation. Better to work 50 qualified contacts well than blast 500 cold ones.

---

## Sequence Overview

| Step | Day | Angle | CTA |
|------|-----|-------|-----|
| Email 1 | Day 0 | Trigger hook — observation about their business | One-line reply to confirm interest |
| Email 2 | Day 3 | Industry data — reframe the cost of slow follow-up | Interest-based reply CTA |
| Email 3 | Day 7 | Value-add — the free Lead Response Audit | Low-commitment booking ask |
| Email 4 | Day 14 | Breakup — respectful close, door stays open | No ask |

Each email stands alone. Do not assume the prospect read the previous one.

---

## Email 1 — Day 0
### The Trigger Hook

**Timing:** Send Day 0, between 7:30–9:00 AM or 4:00–5:30 PM prospect local time (Tuesday–Thursday).

**Subjects (A/B test — rotate 50/50 across cohort, track opens for 2 weeks before picking winner):**
- `lead follow-up`
- `quick question about [Agency Name]`

**Body Copy:**

> Hi [First Name],
>
> Noticed [Agency Name] is running [paid channel — e.g., Google/Meta] ads for [client vertical or their own lead gen]. Generating inbound is the hard part — most agencies lose leads on the response side.
>
> The average business takes 47 hours to respond to a lead. First responder wins 78% of the time.
>
> I built a system that replies to every inbound in 47 seconds, around the clock. Curious whether that's a gap you're trying to close?
>
> — Rhigden

**Word count:** 72 words.

**Personalization Slots & Research Instructions:**

| Slot | What to Research | Where to Look |
|------|-----------------|---------------|
| `[paid channel]` | Is the agency running ads for clients, or using paid to generate their own leads? Look for "Google Partner," "Meta ads" mentions on their site, or active ads in Meta Ad Library. | Meta Ad Library, Google Ads transparency, agency website |
| `[client vertical]` | What industries do they serve? Pulling a specific niche ("real estate leads," "home services") makes the first line land harder. | Agency homepage, case studies, LinkedIn "About" |
| `[Agency Name]` | Confirm exact company name as used in their branding. | LinkedIn, website header |

**Minimum bar:** Have at least the paid channel signal before sending. Without a real observation, this email reads like every other one.

**Strategy Annotations:**

- **Line 1** names something specific they're doing (running paid ads), not a generic compliment. This passes the "could you send this to anyone?" test — the answer should be no.
- **The 47-hour / 78% statistics** are dropped without attribution because in a cold email, citation clutter kills flow. The numbers do the work; skeptics will Google them.
- **"Curious whether that's a gap you're trying to close?"** is an interest-based CTA, not a meeting request. It's easy to reply yes or no. Low friction is the goal.
- **No company intro, no credentials, no pricing** — none of that serves the reader here. They don't care who Rhigden is yet. They care if the problem resonates.
- **Sign-off is first name only** — a single word. Titles and company names in the signature add noise and feel vendor-y at this stage.

---

## Email 2 — Day 3
### The Industry Data Reframe

**Timing:** Send Day 3, same send window. Do not send on Monday or Friday.

**Subjects (A/B test — switch to whichever subject from Email 1 did NOT win, so each contact gets variety):**
- `63% of leads`
- `response time question`

**Body Copy:**

> Hi [First Name],
>
> Different angle on what I mentioned [day of week Email 1 was sent]:
>
> 63% of leads never get a response at all. Not slow — never. For agencies billing clients on lead gen, that's a liability sitting in the CRM.
>
> The ones closing more from the same ad spend aren't hiring more SDRs. They've automated the first touch so no lead goes cold in the first 5 minutes. That window is where 21x more conversions happen.
>
> If it's not already solved on your end, I'd like to show you what we built. Worth a look?
>
> — Rhigden

**Word count:** 91 words.

**Personalization Slots & Research Instructions:**

| Slot | What to Research | Where to Look |
|------|-----------------|---------------|
| `[Day of week reference]` | Replace with actual day Email 1 was sent. Adds a human touch — feels like a person tracking a thread, not a drip. | Send log / sequence tool |
| Optional: `[specific pain signal]` | Are they actively hiring SDRs or sales roles? If so, add one line: "Noticed you're hiring for sales — that usually means volume is outpacing response capacity." | LinkedIn Jobs, Indeed |

**Strategy Annotations:**

- **"Different angle"** signals this isn't a copy-paste check-in. It tells the reader upfront that something new is coming, which earns another few seconds of attention.
- **"For agencies billing clients on lead gen, that's a liability"** ties the industry stat directly to their business model. It's not abstract — it's their reputation and retention at stake.
- **The SDR mention** is a deliberate jab at the common alternative solution. It plants the frame that automation is smarter than headcount, without explicitly saying so.
- **"Worth a look?"** is a softer CTA than Email 1. It's designed to get a "yes, what is it?" reply, not a meeting booked. Keep the ask small at this stage.
- **No pricing, no demo offer yet** — still in the problem-amplification phase.

---

## Email 3 — Day 7
### The Free Audit Offer

**Timing:** Send Day 7, same send window. This is the first email that makes a direct offer.

**Subjects (A/B test):**
- `free audit`
- `your lead response time`

**Body Copy:**

> Hi [First Name],
>
> We do something called a Lead Response Audit — 20 minutes, no charge, no pitch.
>
> We look at where leads are coming in for [Agency Name], how fast they're being touched, and where the drop-off is. You walk away with a clear picture of what's leaking, whether you work with us or not.
>
> Given you're [specific signal — running paid, scaling a lead gen offer, etc.], it seemed worth mentioning.
>
> Want to grab a slot? I have [two times] open next week.
>
> — Rhigden

**Word count:** 87 words.

**Personalization Slots & Research Instructions:**

| Slot | What to Research | Where to Look |
|------|-----------------|---------------|
| `[specific signal]` | Reference one observable thing from research — running paid ads, recently launched a new service, team growing, etc. This is the "why now, why you" bridge. | LinkedIn, company website, Meta Ad Library |
| `[two times]` | Offer 2 specific calendar slots (e.g., "Tuesday at 10 AM or Thursday at 2 PM EST"). Vague "next week" gets pushed off. Specific times feel real and create mild commitment. | Your calendar |

**Strategy Annotations:**

- **"No pitch"** in the first line is counterintuitive but effective. It removes the biggest objection before the reader can form it. The prospect's guard drops.
- **"Whether you work with us or not"** is the credibility sentence. It signals confidence — you're not afraid to give value without a guaranteed return. That makes the audit feel safe to accept.
- **Naming the specific signal** keeps this from feeling like a generic blast. The reader should think "he looked at our business."
- **Two specific times** instead of a Calendly link creates a more personal feel and a binary yes/no decision. Calendly links in cold email feel impersonal at step 3.
- This is the first email asking for time. Only appropriate now — not in Email 1. That ordering matters.

---

## Email 4 — Day 14
### The Breakup

**Timing:** Send Day 14, same send window.

**Subjects (A/B test):**
- `closing the loop`
- `last note`

**Body Copy:**

> Hi [First Name],
>
> Sending one last note — don't want to keep filling your inbox.
>
> If timing is off or this isn't relevant right now, completely understand. If lead response ever becomes a priority, the offer stands.
>
> Either way, good luck with [something specific — Q2, a campaign, a launch, their business in general].
>
> — Rhigden

**Word count:** 52 words.

**Personalization Slots & Research Instructions:**

| Slot | What to Research | Where to Look |
|------|-----------------|---------------|
| `[something specific]` | A genuine, specific good wish — a product launch visible on their site, a campaign running, an award they won, a new hire. Avoid generic "with your business." The specificity matters here. | LinkedIn recent posts, company website, news |

**Strategy Annotations:**

- **This email has no ask.** That's intentional. The absence of a pitch is the pitch. It says: "I respect your time, I'm a professional, and I'm not desperate."
- **"Timing is off"** is a face-saving exit for the reader. Many non-responses are about timing, not disinterest. This framing lets them reply later without awkwardness.
- **"The offer stands"** is the door-left-open signal. No expiry pressure, no false urgency. Founders remember the vendors who didn't hound them.
- **The specific good wish** is the most important personalization in the whole sequence. It's the last impression. A generic "good luck with your business" reads as copy-paste. A genuine one is memorable.
- **Do not add a P.S. with another ask.** The breakup is only powerful if it's clean.

---

## Sequence Timing

| Day | Step | Delay from previous |
|-----|------|---------------------|
| 0   | 1    | —                   |
| 3   | 2    | +3 days             |
| 7   | 3    | +4 days             |
| 14  | 4    | +7 days             |

---

## Exit Conditions

- Lead replies → `email_sequence_step = -1`, sequence stops immediately
- Lead replies 'unsubscribe' → same
- Bounce or complaint → `status = bounced/complained`, never retry
- Contact books a meeting → remove from sequence
- Hard bounce → remove and flag domain for review
- Cal.com audit booked → move to sales pipeline

---

## Subject Line Guidance

Good cold email subject lines do one thing: get the email opened without misleading. They should look like internal messages — something a colleague would send, not something with a marketing budget behind it.

**What works:**
- 2–4 words, all lowercase, no punctuation
- Problem- or topic-adjacent, not product-adjacent (`lead follow-up` not `AI automation for agencies`)
- Slightly ambiguous — enough to create mild curiosity without being cryptic
- Never include the prospect's first name (overused, screams automation)
- Never fake `Re:` or `Fwd:` prefixes

**What kills opens:**
- Anything that sounds like an offer or an ad (`Grow your pipeline with AI`)
- Excessive personalization that reads as a mail merge (`Hey [First Name], saw you at [Event]`)
- Question marks in the subject (often flagged by spam filters and by humans as clickbait)
- All-caps, exclamation marks

**For this sequence, the two strongest subjects are:**
- `lead follow-up` — plausible internal message, high curiosity gap
- `63% of leads` — specific data in a subject line creates a pattern interrupt; reader wants to know what the stat means

**Testing protocol:** A/B test subject lines across cohorts of at least 50 contacts per variant. Wait 14 days before declaring a winner. Do not test more than 2 variants at once — the signal gets too noisy.

---

## Personalization Research Checklist

Run this for each prospect before enrolling them. Budget 10–15 minutes per contact for ICP-quality targets.

**Business signals:**
- [ ] Are they running paid ads? (Meta Ad Library, Google Ads transparency)
- [ ] What industries do they serve / what's their lead gen niche?
- [ ] Are they publicly posting about lead gen results, pipeline growth, or ad spend?
- [ ] Do they have a lead magnet, demo form, or contact request form? (Test response time personally if possible)
- [ ] Any recent service launches or pricing page updates?

**Hiring signals:**
- [ ] Are they hiring SDRs, sales reps, or account executives? (LinkedIn Jobs, Indeed)
- [ ] Headcount growth in last 6 months? (LinkedIn employee count history)

**Founder/CEO signals:**
- [ ] Recent LinkedIn posts — topics, frustrations, wins?
- [ ] Have they written or shared anything about lead gen, sales, or growth?
- [ ] Any conferences, podcast appearances, or press?

**Red flags to filter out:**
- [ ] Company under 5 or over 50 employees (outside ICP)
- [ ] No visible paid acquisition (wrong pain point)
- [ ] Agency that sells lead response services themselves (wrong fit)
- [ ] Recent funding that would suggest they already have this solved

**Minimum bar to send:**
At least one specific, observable signal that connects to the lead response problem. No generic blasts.

---

## LinkedIn Touch Integration

Cold email works better when paired with a LinkedIn presence. The goal is not to bombard — it's to be a recognizable name when the email lands.

**Timing and actions by step:**

| Email Step | LinkedIn Action | Timing | Notes |
|------------|----------------|--------|-------|
| Before Email 1 | Send a connection request | 1–2 days before Day 0 | No note, or a short neutral note ("Came across [Agency Name] — would like to connect"). Never pitch in the request. |
| Email 1 sent | Like or comment on a recent post | Same day or within 24 hours | Genuine engagement only — comment something specific if you have something real to say. Don't force it. |
| Email 2 (Day 3) | No LinkedIn action needed | — | Let the email breathe |
| Email 3 (Day 7) | Send a LinkedIn DM if still unconnected | Day 6 | One-liner: "Sent you a note about lead response — figured LinkedIn might be easier. Happy to chat if useful." |
| Email 4 (Day 14) | No LinkedIn action on breakup day | — | Don't double-up on the breakup. It undercuts the intent. |
| After sequence ends | Follow/watch for future signals | Ongoing | If they post about hiring sales, launching a new service, or winning a big client — that's a re-entry trigger. Reach out fresh with a new angle. |

**What not to do on LinkedIn:**
- Don't send a pitch in the connection request
- Don't message the same day as an email (feels coordinated and aggressive)
- Don't comment "Great post!" — it reads as spam farming
- Don't endorse skills you don't know they have

---

## Technical Notes for the Email System

**Threading:**
- Emails 2–4 should thread under Email 1 using the same `Message-ID` and `In-Reply-To` headers.
- This keeps the conversation in a single thread in the prospect's inbox — feels more human, less like a blast.
- Subject lines for emails 2–4 can vary (they appear in the thread, not as new subjects in the inbox list).

**Send windows:**
- Tuesday through Thursday only
- 7:30–9:00 AM or 4:00–5:30 PM prospect local time
- Avoid Monday (inbox overload), Friday (pre-weekend disengagement), and holidays

**Daily sending caps (domain warm-up if new):**
- Week 1–2: Max 20 emails/day
- Week 3–4: Max 40 emails/day
- Week 5+: Max 75 emails/day
- Never send more than 100/day per domain on a new domain; use a warmed domain if possible

**Tracking:**
- Enable open tracking but weight it lightly (noisy signal — many email clients auto-open)
- Weight reply rate and click rate more heavily
- Track: open rate, reply rate (positive + negative), unsubscribe rate, bounce rate
- Target benchmarks: >30% open, >5% reply rate (above industry average of 1–3%)

**Sequence pause triggers:**
- Contact replies (any reply — pause immediately, route to manual)
- Contact books a meeting — remove from sequence
- Contact unsubscribes — remove from all sequences permanently
- Hard bounce — remove and flag domain for review

**Personalization variable fallbacks:**
- If `[paid channel]` not found → fallback to "running campaigns for clients" (generic but not wrong)
- If `[specific signal]` not found → do not send Email 3 without it; pause and manually research or skip to Email 4
- If `[something specific]` not found for Email 4 → use "with the year ahead" as a last resort

---

## Quality Check — Final Gut Test

Before activating this sequence, read each email aloud and ask:

1. Does it sound like a human wrote it, or a template?
2. Would I reply to this if it landed in my inbox?
3. Is there one clear, low-friction ask — nothing more?
4. Does the personalization connect directly to the problem, or is it decorative?
5. Did I remove every sentence that serves the sender instead of the reader?

If any answer is "no," revise before sending. One genuinely good email beats five mediocre ones.

---

> [!note] Alignment Check
> - [x] Opens with their world, not our pitch
> - [x] Each email adds a new angle — no "just checking in"
> - [x] Trigger hook with real research in Email 1
> - [x] Industry data reframe in Email 2 (63% stat, 21x conversion)
> - [x] Free Lead Response Audit offer in Email 3 — specific, two calendar slots
> - [x] Breakup in Email 4 — clean, no ask, door open
> - [x] No "AI" in subject lines
> - [x] 47-hour response / 78% first-responder in Email 1
> - [x] One CTA per email
> - [x] Tone: founder-to-founder, not vendor
> - [x] CAN-SPAM footer on every email
> - [x] No mention of [[Proposal Machine]], [[UGC + Social Proof]], [[Client Reporting]], or [[Content Distribution]]
> - [x] Pricing intentionally excluded — introduce only after a reply establishes fit

---

## Key Messages

| Focus | Proof Point |
|-------|-------------|
| Response time gap | 47-hour industry average — leads decide in 5 minutes |
| First responder wins | 78% of buyers choose whoever responds first |
| The invisible leak | 63% of leads never get a response at all |
| Qualification lift | 21x more likely to qualify when responding in 5 min vs 30 min |
| What we built | < 60-second AI response, 24/7, in the founder's tone |
| Low-friction entry | Free Lead Response Audit — 20 min, no charge, no pitch |
| Fear of change | "Here's what won't change" — they keep their tools, we run the engine |

---

*Sequence version: 3.0 | Built for Synto Labs | April 2026*
*Pricing is intentionally excluded from all emails — introduce only after a reply establishes fit.*
