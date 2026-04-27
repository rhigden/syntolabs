# First-Client Pilot Playbook

> **How to run your first pilot that becomes a case study.**

---

## Why a Pilot, Not a Pitch

The first client is not a sale. It's a proof point. Everything you do during this engagement — every email, every metric, every screenshot — either becomes evidence that the system works, or it becomes a learning that makes the next one faster.

The pilot structure exists because early buyers need a lower-risk way to say yes. The 48-hour delivery guarantee removes the "what if it doesn't work" objection before they even ask. The pilot is how you get to yes.

---

## 1. Pilot Structure

### The Frame

There are two ways to structure a first client engagement:

| Structure | When to Use | What It Looks Like |
|---|---|---|
| **Free Pilot** | When the prospect is genuinely skeptical, has budget authority, and you need a reference case | Full 48-hour build delivered free. You get: case study rights, testimonial, 3-month look at their data. They get: a working system, zero risk. |
| **Paid Pilot** | When the prospect understands the value and wants skin in the game | $500–$1,000 credited toward the $2,500 build fee. Remaining $2,000 due at go-live. Converts to full $2,500 + $1,500/mo at Day 30. |

### Which Structure to Use

- **Use Free Pilot** when: you have zero case studies, the prospect is a strong ICP fit, and they have the budget to pay but need proof first.
- **Use Paid Pilot** when: the prospect wants to move forward but needs a lower entry point, or when you want to test the conversion motion without giving away the farm.

> [!note] The guarantee does the heavy lifting
> The 30-day full refund guarantee ($offer.md) already removes the "what if it doesn't work" objection. The pilot structure is not about reducing your risk — it's about giving a skeptical buyer a structured way to say yes.

### Pilot Terms to Lock In (Verbally, Then in Writing)

Before any work starts, confirm:

1. What gets built (scope — see Section 3)
2. When it goes live (48 hours from access received)
3. What success looks like (metrics — see Section 6)
4. What happens if it doesn't work (30-day refund, no friction)
5. Case study rights: "We'll share the results with your name and company, in aggregate, on our website."

---

## 2. Discovery Call Script — Pilot Qualification

Use this adapted version of the existing audit script (`4-client-onboarding.md`) for pilot calls. The goal is not to pitch — it's to qualify.

### Pre-Call

- Pull their CRM record: lead volume, current response time (ask if not in record), tools they use.
- Review any prior emails or replies from the outbound sequence.
- Flag: if they're already responding to leads in under 60 seconds, they're not a fit.

### Opening (0–2 min)

> "Hi [Name]. Thanks for making time. The way this works is simple: I ask questions about how leads come into your world, you tell me where it breaks down, and at the end I tell you honestly whether what we build is the right fix. No pitch. Sound good?"

### Diagnosis (2–15 min)

Ask one question, then shut up and listen.

**Question 1 — Lead Flow**
> "Walk me through how a new lead comes in — from the moment they fill out a form or click an ad to the moment someone on your team responds. Where does it typically sit?"

*Listen for: response time, who's responsible, what happens nights/weekends, what happens when no one's available.*

**Question 2 — Volume and Pain**
> "On a typical week, how many leads are coming in, and how many of those are you catching within an hour?"

*Listen for: volume >5/week (enough to matter), response time >30 min (they have a problem), gaps on nights/weekends (clear 24/7 need).*

**Question 3 — The Cost of the Gap**
> "Has a lead ever come in and you later found out they'd already signed with someone else — or they tell you 'I filled that out days ago'?"

*Listen for: lost deals they can attribute to slow response. This is the gold. If they say yes, you've found the trigger.*

**Question 4 — Current Tools**
> "What are you using today to manage leads — forms, CRM, anything else?"

*Listen for: HubSpot, Salesforce, Calendly,Gravity Forms, etc. You need to know what you're integrating with.*

### The Connect (15–20 min)

Only connect the problem to the solution after they've named it.

> "So what I'm hearing is: leads are coming in [when], but the response is happening [when]. By the time someone on your team sees it, [what's happening]. Sound right?"

Wait for them to confirm.

> "That's the gap. What we build is an engine that sits behind [their form/their CRM/their inbox] and responds to every new lead in under 60 seconds — 24/7, including at 11 PM on a Sunday. The leads stop going cold. You can review everything in the morning."

### Pilot Offer (20–25 min)

> "Here's how I'd propose we start: we run a pilot on your inbound leads — full build, live system, real responses. Forty-eight hours from the time we have access. No charge for the pilot itself. If it works and you want to keep it, it's $[price] to build plus $[price]/month to run. If it doesn't work, full refund, no questions. Fair?"

*Objection handlers:*
- "We want to think about it" → "What specifically do you want to think about?"
- "Can we see a demo first?" → "You're looking at one right now — the system that booked this call is the same engine I'd build for you, except yours would respond to your inbound leads instead of cold prospects."
- "Our situation is complicated" → "That's exactly why I'd rather build something specific to your setup than show you a generic demo."

### Close (25–30 min)

> "If you're ready to move forward, the next step is a 30-minute kickoff where we map your lead flow, you give us access to [the form/the CRM/your Calendly], and we start building. We can have something live in 48 hours. Does that work for you?"

If yes → send kickoff scheduling email within 1 hour with Calendly link.
If no → ask what would need to be true for them to say yes. Log it. Follow up in 3 days.

---

## 3. Pilot Scope Definition

### What Gets Delivered in 48 Hours

| Deliverable | Description |
|---|---|
| **Lead response playbook** | Built from the discovery call: ICP definition, qualifying questions, disqualifying conditions, routing logic |
| **Resend integration** | Connected to client's lead source (form, CRM, or direct input) |
| **Automated response flow** | AI-generated reply in <60 seconds to every new lead, 24/7 |
| **Qualification routing** | Hot leads → Calendly link. Cool leads → nurture sequence. |
| **QA test run** | 5 test leads run through the system before go-live confirmation |
| **Dashboard snapshot** | Before/after response time baseline documented |

### What Gets Deferred (Post-Pilot)

Everything beyond the core response engine is deferred until after the pilot converts:

- Custom CRM field mapping beyond standard lead fields
- Multi-step nurture sequences beyond the first response
- A/B variant copy testing
- Advanced lead scoring beyond hot/warm/cool
- Integration with additional tools beyond the primary lead source
- Weekly optimization reviews (start after go-live, Day 3)

> [!important] Don't promise deferred features
> If they ask about something deferred, say: "We'll get to that after the pilot is live and we've proven the core engine works. I don't want to build things we haven't tested yet."

---

## 4. Client Intake Form

Send this immediately after they confirm the pilot. No work starts until this is complete.

### Information Required

**Company & Contact**
- Company name, website, your direct contact email
- Founder/decision-maker name and cell (for urgent Slack/text)

**Lead Source to Connect**
- Primary lead capture point (website form URL, CRM type, landing page)
- Current response process: who gets notified, how, from what inbox
- Current average response time (your estimate is fine if they don't know)

**Calendly / Scheduling**
- Calendly link or scheduling tool they use
- If they don't have one: create one and send them the link to connect

**ICP Definition (3 questions)**
1. What does a "perfect lead" look like for you? (company size, industry, trigger event)
2. What would disqualify a lead from wanting a demo? (budget, timeline, wrong industry)
3. What should happen to a lead after they respond — what's the next step?

**CRM Access**
- CRM platform name and login (for lead logging post-response)
- If no CRM: we use a shared Google Sheet or AirTable

**Email Provider**
- Primary domain emails are sent from (for reply-to routing)
- If using a shared inbox: login credentials or API key for Resend integration

**Their Voice**
- 2–3 example emails they've sent to leads in the past (forwarded is fine)
- Any phrases, offers, or language they specifically use
- Anything they specifically don't want said

---

## 5. 48-Hour Delivery Checklist

### Hour 0 — Kickoff Confirmed

- [ ] Signed pilot agreement received (email confirmation counts)
- [ ] All intake form fields completed
- [ ] Lead source access granted (form URL, CRM credentials, or equivalent)
- [ ] Calendly link received
- [ ] ICP definition confirmed
- [ ] Resend account connected (or created on their behalf)
- [ ] CRM connection established
- [ ] Clock starts: note exact start timestamp

### Hours 1–8 — Build the Playbook

- [ ] Review example emails from client for voice match
- [ ] Draft lead qualification questions (3–5 qualifying, 2–3 disqualifying)
- [ ] Define routing logic: hot → Calendly, warm → nurture, cold → background
- [ ] Map response time baseline (when did last lead come in, when was it responded to?)
- [ ] Create first-draft reply copy in client's voice

### Hours 9–16 — Integration

- [ ] Connect Resend to client's lead source (form webhook, CRM, or direct)
- [ ] Configure email sending domain and authentication (SPF, DKIM, DMARC)
- [ ] Set up lead enrichment (company data, fit scoring)
- [ ] Configure reply-to routing (all replies route to client's inbox)
- [ ] Test: send a test lead through manually — verify <60 second delivery

### Hours 17–32 — QA and Calibration

- [ ] Run 5 test leads through the full flow
- [ ] Verify: response time under 60 seconds on each
- [ ] Verify: hot leads receive Calendly link, others receive appropriate response
- [ ] Verify: no email goes to spam on major providers (test with 3 seed accounts)
- [ ] Review copy: does it sound like the client? Flag any phrases that need adjustment
- [ ] Document: before/after response time baseline

### Hours 33–48 — Go-Live

- [ ] Send go-live confirmation to client with:
  - Exact response time measured
  - 3 example replies the engine will send
  - Instructions for reviewing leads and responses
  - What to do if they want to adjust the copy
- [ ] Set up monitoring: lead response time alerts if >60 seconds
- [ ] Schedule Day 3 check-in email (automated or manual)
- [ ] Log pilot start timestamp in CRM

---

## 6. Success Metrics for Pilot

These are the four numbers that determine whether the pilot converts to paid.

| Metric | How to Measure | Target |
|---|---|---|
| **Response time** | Timestamp of lead submission vs. timestamp of first response | Under 60 seconds, 24/7 |
| **Lead capture rate** | Leads responded to ÷ total leads received (during pilot window) | 100% — every lead gets a response |
| **Qualification rate** | Leads marked hot ÷ total leads responded to | Depends on ICP — document for baseline |
| **Client time saved** | Estimated hours/month saved = (leads/week × avg. response time saved) ÷ 60 | 15+ hours/month triggers the guarantee |

### Document at Pilot Start (Baseline)

Before go-live, capture:
- Current average response time (ask the client or estimate from last lead timestamp)
- Weekly lead volume (approximate is fine)
- What the current response process looks like (manual, by whom)

### Document at Day 3 Review

- Response time actuals: min, max, average
- Volume: how many leads came in, how many responded to
- Any leads that fell through the cracks (failure = immediate escalation)
- Client feedback: what they noticed, what surprised them

### Document at Day 30 Review

- 30-day totals: leads processed, response time average, qualification rate
- Hours saved (calculated)
- Any expansion conversations needed
- Testimonial or case study quote (see Section 8)

---

## 7. Conversion to Paid

The pilot converts to the standard engagement at Day 30 if the metrics meet the success threshold.

### The Conversion Conversation (Day 28–30)

Do not wait until Day 30. Start the conversation on Day 28.

> "Hi [Name]. We've been running the pilot for [X] weeks. I want to share what we've seen and talk about what comes next — whether that's continuing or not. Are you available for 20 minutes this week?"

### What to Show (Day 30 Review)

1. **The four metrics** — Response time, capture rate, qualification rate, hours saved
2. **The baseline comparison** — "Before: leads sat for [X] hours. After: [Y] seconds."
3. **The guarantee check** — "You've saved [X] hours this month. The guarantee threshold is 15 hours, so you're [above/below]."

### Pricing Options

Present the two tiers without over-explaining:

| Tier | Price | For |
|---|---|---|
| **The Build** | $2,500 one-time | They want the system and will manage it themselves |
| **Build + Run** | $2,500 + $1,500/mo | They want it built, running, and optimized — without managing it |

Default recommendation: Build + Run. If they push back, The Build is always available.

### If Metrics Are Below Threshold

If hours saved are below 15/month at Day 30:
- Extend the pilot by 2 weeks at no charge
- Run a rapid optimization sprint (copy, routing, enrichment)
- Re-measure at Week 6
- If still below threshold: process the full refund, no negotiation
- Log the failure case — you need this as much as the success case

---

## 8. What to Document

This is the case study infrastructure. Everything here gets captured regardless of whether the pilot converts.

### Metrics to Capture (For Every Pilot)

**At start:**
- Company name, founder name, contact email
- Industry, company size, primary lead source
- Current weekly lead volume
- Current average response time (before)
- Current response process (who, how, when)

**At Day 30:**
- Response time (after): average, min, max
- Leads processed in 30 days
- Qualification rate
- Hours saved (calculated)
- Any revenue-attributed wins (leads that booked calls or signed because of fast response)

**Quote** — Ask for this at the Day 30 review:
> "If you were describing this to another agency founder in two sentences, what would you say?"

### Case Study Template

```
[Company Name] — [Industry]
[Company Size] · [Location]

Challenge: [1 sentence on their lead response problem]
Solution: [What Syntolabs built]
Results:
  - Response time: [before] → [after]
  - Leads processed: [X] in 30 days
  - Time saved: [X] hours/month
  - [Any revenue-attributed wins]

"[Quote from founder]"
```

---

## 9. Escalation Path

If the client isn't seeing value, move up this path. Do not wait for them to complain.

### Day 3 — First Check-In

- Email or call: "Hey, wanted to check in — did you see the system go live? Any questions?"
- If no response in 24 hours → follow up once
- If still no response at Day 5 → schedule a 15-minute screen share walkthrough (same day)

### Day 5 — Walkthrough (If Needed)

- Get on a call and show them the dashboard live
- Walk through: where leads come in, what the response looks like, where to find replies
- Ask: "What's confusing? What's not what you expected?"
- Fix what they flag, same day

### Day 14 — Mid-Pilot Review

- Share the metrics: response time, volume, capture rate
- Ask: "Is this working the way you expected? What's missing?"
- If they're happy → start planting seeds for the conversion conversation
- If they're skeptical → ask specifically what's not working and fix it

### Day 28 — Conversion or Refund Decision

- If metrics are strong and client is engaged → convert to paid
- If metrics are weak → extend 2 weeks, run optimization sprint
- If metrics are weak and client is disengaged → process refund, thank them, ask for feedback
- If client wants to cancel before Day 30 → process refund per guarantee, no friction

### Failure Is a Data Point

Every pilot that doesn't convert teaches you something. Log:
- Where the prospect found out the problem wasn't what they thought
- What metric was missing or wrong
- What you would do differently in discovery

---

## 10. Paper Trail

Capture everything. A case study is only as strong as the documentation behind it.

### Email Archive

Keep a folder (Gmail label, Outlook folder, whatever) called `Syntolabs Case Study — [Client Name]`. BCC yourself on every email to the client, or forward relevant threads manually once a week.

Required emails to capture:
- [ ] Discovery call scheduling confirmation
- [ ] Pilot agreement / scope confirmation
- [ ] Kickoff confirmation with access received
- [ ] Go-live confirmation with metrics snapshot
- [ ] Day 3 check-in
- [ ] Day 14 mid-pilot review
- [ ] Day 30 conversion conversation
- [ ] Testimonial / quote confirmation (ask via email: "Can you confirm the quote in writing?")

### Metrics Screenshots

Take these on the days noted. Save as PNGs with the date in the filename.

**Day 0 (Baseline):**
- [ ] Screenshot of lead source showing last response time
- [ ] Screenshot of CRM showing lead volume (before)

**Day 3:**
- [ ] Screenshot of Resend dashboard showing response times
- [ ] Screenshot of lead log showing <60 second responses

**Day 30:**
- [ ] Screenshot of 30-day summary (response time average, volume, capture rate)
- [ ] Screenshot of any leads that converted (booked call, signed, etc.)

### Metric Log (Google Sheets or AirTable)

Create a single shared sheet for this pilot with tabs:

```
Tab 1: Lead Log
  - Date | Lead Source | Time Received | Time Responded | Response Time (min) | Qualification | Next Step

Tab 2: Weekly Summary
  - Week | Leads Processed | Avg Response Time | Hot Leads | Conversions

Tab 3: Client Notes
  - Date | Note | Source
```

### Testimonial Capture

Ask at Day 30 review, in writing:
> "Would you be willing to share a brief quote about your experience? It can be attributed to you by name or kept anonymous — whichever you prefer."

If they say yes, get it in writing in the same thread. Do not rely on memory.

---

## Quick Reference Card

```
BEFORE THE CALL
  - Pull CRM record
  - Verify lead volume > 5/week
  - Confirm response time > 30 min (if known)

DISCOVERY CALL
  - Ask: lead flow, volume, cost of gap, current tools
  - Connect problem → solution (only after they name it)
  - Offer: pilot (free or paid credit) → full engagement at Day 30

INTAKE
  - Lead source access, Calendly, ICP definition, 2–3 example emails
  - No access = clock doesn't start

48-HOUR BUILD
  - Hours 0–8: Playbook + copy
  - Hours 9–16: Integration + QA
  - Hours 17–32: Test + calibrate
  - Hours 33–48: Go-live + confirmation

DOCUMENTATION
  - Baseline metrics before
  - Weekly snapshots during
  - 30-day summary at close
  - Screenshots at Day 0, Day 3, Day 30
  - Testimonial in writing

CONVERSION
  - Day 28: Start the conversation
  - Day 30: Show metrics + present tiers
  - Below threshold: extend 2 weeks + optimize
  - Still below: refund, no friction, log the learning
```

---

## File Map — Where This Lives

| Document | Location |
|---|---|
| This playbook | `operations/sops/first-client-pilot.md` |
| Core offer | `operations/context/offer.md` |
| Client onboarding SOP | `operations/sops/4-client-onboarding.md` |
| Email templates | `outbound/email_bud/templates.py` |
| Lead enrichment SOP | `operations/sops/1-lead-enrichment.md` |
| Reply playbook | `operations/sops/3-reply-playbook.md` |
