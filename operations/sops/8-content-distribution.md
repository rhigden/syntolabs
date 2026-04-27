---
title: Content Distribution
date: 2026-04-02
tags:
  - sops
  - content
  - distribution
aliases:
  - Content Distribution SOP
---

# 8. Content Distribution

Turns one piece of content into 10 distribution-ready formats and schedules them across LinkedIn, Twitter/X, Instagram, and email — consistent brand presence without a content hire.

---

## Big Picture

```
CONTENT PIECE ARRIVES
(blog, testimonial, case study, client win)
       ↓
EXTRACT CONTENT SEED
(problem → mechanism → result, 3 sentences)
       ↓
CHECK PERMISSIONS
(client approval on file? what formats allowed?)
       ↓
REPURPOSE INTO 10 FORMATS
(Roberto generates all 10 from the seed)
       ↓
SCHEDULE TO CALENDAR
(assign to platform slots, queue to tools)
       ↓
PUBLISH + MONITOR
(weekly review Mon, monthly performance review)
       ↓
UGC BRIEF (if client content)
(3 versions, client approval, then post)
```

---

## Who's Doing What

| Roberto handles | You handle |
|---|---|
| Generates all 10 content formats from the seed via `content_distribution.py` | Identifies the content piece and confirms it has a real result (metric, before/after) |
| Produces the content pack file with all formats ready to use | Writes the 3-sentence content seed (problem, mechanism, result) |
| Schedules content to platform tools (Buffer, Later, Resend) | Confirms permissions are on file before any client content goes out |
| Tracks distribution cadence and flags gaps | Makes the go/no-go call on each format |
| Creates UGC briefs in 3 versions (Proof / Story / Minimal) | Sends UGC briefs to clients and handles approval |
| Archives stale content packs after 30 days | Reviews scheduled content every Monday |

---

## Step-by-Step Procedure

### 1. Create Content Input

1. Identify the content piece. It must have a specific result — a metric, a before/after, or a named outcome. Vague opinion pieces don't work.
2. Extract the content seed (3 sentences max):
   - **Problem (before):** one sentence, specific pain point
   - **Mechanism:** one sentence, the insight or what was done
   - **Result:** one sentence, metric or outcome
3. Name the distribution focus: Proof / Education / Myth-bust / Behind-the-scenes / Industry take. Format it as: `"[Topic]: [Unexpected result or lesson] for [ICP audience]"`
4. Check permissions before anything goes out:
   - Client testimonial → written approval on file required
   - Client case study → explicit approval per format
   - Syntolabs own content → no permission needed
   - Client deliverables → only if explicitly agreed
5. Create content brief at `ops/content-packs/[topic-slug]-[YYYY-MM-DD].md` with seed, key quotes, supporting data, and approved formats.
6. Do not proceed to Step 2 until the seed is specific (3 real sentences) and permission is confirmed.

### 2. Repurpose Into 10 Formats

7. Run the content distribution pipeline — Roberto produces all 10 formats from the seed:

| # | Format | Specs |
|---|---|---|
| 1 | LinkedIn post | 300–1,300 chars. Hook first line. Insight by line 3. CTA at end. Max 3 hashtags. |
| 2 | Twitter/X thread | 3–5 tweets, 280 chars each. One insight per tweet. Last tweet = CTA. |
| 3 | LinkedIn carousel | 5–7 slides, max 40 words/slide. Title → Problem → Mistakes → Fix → CTA. |
| 4 | Instagram caption | 150–500 chars. Punchy hook. 3–4 sentences, one idea. Max 9 hashtags. |
| 5 | Email newsletter blurb | 80–150 words. Subject = one insight. Problem → mechanism → result → soft CTA. |
| 6 | Quote card | 10 words or less. Stand-alone meaning. Attributed. Screenshot-friendly. |
| 7 | Short video script | 55–65 sec. 0–3s hook, 3–15s problem, 15–40s insight, 40–55s result, 55–65s CTA. |
| 8 | Ad copy variant | Headline max 40 chars, body max 125 chars. Two variants (result / pain). A/B test. Kill loser in 7 days. |
| 9 | Slack/Discord message | 100–300 chars. Be useful first. Share what happened + result. No naked links. |
| 10 | Case study snippet | 50–100 words. Client type, problem, solution, metric, one-line testimonial. |

8. If a format can't be produced from the input, skip it and note the reason in the content pack. Don't force-fit.

### 3. Schedule and Distribute

9. Open the content calendar at `ops/content-calendar/[month]-[year].md`. Create it if it doesn't exist.
10. Assign content to platform slots using these minimum cadences:

| Platform | Minimum | Best days |
|---|---|---|
| LinkedIn | 2–3/week | Tue, Wed, Thu |
| Twitter/X | 3–5/week | Mon–Fri |
| Instagram | 1–3/week | Tue, Wed, Thu |
| Email | 1–2/week | Wed or Thu |
| Slack/Discord | As needed | Max 3/week |

11. Prioritize: milestone content (client wins, proof) → time-sensitive content → evergreen repurposes.
12. Queue each format to its tool: Buffer (LinkedIn, Twitter), Later (Instagram), Resend (email), Canva (quote cards), Clay (ad copy). Native apps as backup.
13. Set a reminder for each scheduled piece with date, time, platform, and content pack link.

### 4. UGC Brief Generation (Client Content Only)

14. If the content involves client UGC, pick the right brief type:

**Type 1 — Client Self-Post** (they post on their own channels):
- Pull approved UGC from the proof library. Confirm attribution level.
- Roberto writes 3 versions: Proof-forward / Story-forward / Minimal.
- Send all 3 to client with usage restrictions noted.
- Wait 5 business days. Approved → file at `ops/ugc-briefs/`. Declined → mark declined, use internally only.

**Type 2 — Syntolabs-Hosted** (you post on Syntolabs channels):
- Confirm written approval: platform, attribution, topics to exclude.
- Roberto writes the post in Syntolabs voice.
- Send to client for final approval before posting.
- Post and send client the live link.

**Type 3 — Campaign Amplification** (client wants help distributing a campaign):
- Inventory assets: recording, slides, transcript, attendee quotes, metrics.
- Map assets to formats: recording → 3 clips, slides → carousel, transcript → thread, quotes → quote cards.
- Create amplification plan. Execute on Syntolabs channels or send brief for client channels.

15. File every brief at `ops/ugc-briefs/[client]-[campaign]-[YYYY-MM-DD].md`.

---

## Quick Reference

```
# Full pipeline: input content → 10 formats + calendar
emailbud run content-distribution --input <file> --type <proof|education|mythbust|bts|take>

# Schedule an existing content pack
emailbud run content-distribution --pack <content-pack-path>

# Check what's scheduled this week
cat ops/content-calendar/$(date +%B-%Y | tr '[:upper:]' '[:lower:]').md

# Check UGC + Social Proof module for undistributed content
emailbud run ugc-milestone-check
```

---

## What If Something Goes Wrong

| Situation | What to do |
|---|---|
| Content piece is too vague to extract 3 sentences | Go back to the source. Ask for specifics — a metric, a before/after, a named outcome. Don't proceed without them. |
| Permission not on file for client content | Do not distribute. Mark as pending. Ask client before scheduling anything. |
| Client says "I never approved that post" | Remove from all platforms immediately. Pull the brief file. Show the approval record. Apologize. Log in exception file. |
| Client revokes permission mid-distribution | Remove from all platforms immediately. Update calendar. Log in exception file. |
| Testimonial has no metric | Skip ad copy and proof-line formats. Use education/value-add formats instead. |
| Content sounds generic after generation | Fix the content seed first. Weak seed = weak output every time. |
| Carousel exceeds 40 words on a slide | Cut. If it won't fit in 40 words, the slide has two ideas — split it. |
| Scheduled piece has a broken asset (image, link) | Unschedule immediately. Fix the asset. Reschedule. Never post broken content. |
| Missed a scheduled post | Post manually as soon as you notice. Note in exception log. |
| Scheduling tool is down (Buffer, Later, etc.) | Post manually via native apps. Note the downtime in the calendar. |
| No content available for the week | Check UGC + Social Proof for undistributed approved testimonials. Trigger collection if empty. |
| Content pack is 30+ days old with nothing scheduled | Reassess relevance. Archive if stale. Produce new content from a current milestone. |
| Ad copy unused after 30 days | Repurpose as organic LinkedIn post. Document in content pack. |
| UGC brief sent, no client response in 5 business days | Follow up once. Mark dormant after 10 business days. |
| Post got negative engagement | Engage with comments. Don't delete unless harmful. Log in exception file. |

---

## Key Decisions

1. **Permission is a gate, not a suggestion.** No written permission on file = no distribution. Period. Even if you're 99% sure the client is fine with it, get it in writing first. This protects both sides.

2. **"I'll post it later" = not done.** Content is only done when it's on the calendar with a date, time, platform, and tool. If it's sitting in a content pack unscheduled, it doesn't count.

3. **Vague input = generic output.** If the content seed doesn't have a real metric, a before/after, or a named outcome, don't run it through the pipeline. Go back and get specifics first. The 10 formats are only as good as the 3-sentence seed.

4. **Milestone content always gets priority.** When a client wins, a case study lands, or a testimonial comes in — that jumps the queue. Scheduled evergreen content can wait. Fresh proof can't.

5. **Skip formats that don't fit.** Not every piece of content works in all 10 formats. If you can't extract a 10-word quote, skip the quote card. If there's no metric, skip the ad copy. Note the reason and move on. Forced content is bad content.

---

## Distribution Tools

| Platform | Primary tool | Backup |
|---|---|---|
| LinkedIn | Buffer | Native app |
| Twitter/X | Buffer | Native app |
| Instagram | Later | Native app |
| Email | Resend | Manual send |
| Quote cards | Canva | — |
| Ad copy | Clay | Manual |

---

## Review Cadence

| When | What |
|---|---|
| Every Monday | Review this week's scheduled content. Confirm assets ready. Push gaps to next week. |
| First business day of month | Review last month's performance. Archive 30+ day stale packs. Check minimum cadence met. |
| Ongoing | Track cadence: LinkedIn min 2/week, Twitter min 3/week, Instagram min 1/week, Email min 1/week. |

---

## Scripts

| Script | Trigger | What it does |
|---|---|---|
| `email_bud/cli/content_distribution.py` | Manual | Blog/testimonial/case study → 10 formats + calendar. Use `--input --type` for full pipeline, `--pack` for scheduling existing packs. |
| `email_bud/cli/ugc_milestone_check.py` | Cron (Sat) + manual | Lists active clients without testimonials |
| `email_bud/cli/ugc_collect.py` | Cron (daily) | Formats reply → testimonial in proof library |
| `email_bud/cli/ugc_publish.py` | Manual | Generates 10-format content pack from UGC |
