---
title: Lead Enrichment SOP
date: 2026-04-02
tags:
  - sops
  - lead-enrichment
  - outbound
aliases:
  - Lead Enrichment
  - SOP 1
---

# 1. Lead Enrichment

_Enrich raw leads with website data, score them against the ICP, and route qualified ones into the email sequence._

---

## Big Picture

```
[Raw Lead] → [Preview URLs] → [Enrich via crawl4ai] → [Score & Qualify] → [Route to Sequence]
                                       ↓
                                 [Handle Failures]
```

---

## Who's Doing What

| Roberto handles | You handle |
|---|---|
| Runs enrichment scripts on schedule | Spot-checks URLs before a batch |
| Writes enrichment data back to leads.csv (row-level) | Decides what to do with edge-case leads (partial match, empty sites) |
| Flags failures with error type | Fixes bad URLs in the CSV manually |
| Scores leads (fit_score + engagement) via `rescore-leads` cron | Reviews the exception log for recurring patterns |
| Routes qualified leads into the sequence automatically | Makes the final call on REVIEW PATH leads |

---

## Step-by-Step Procedure

### Step 1 — Preview URLs

1. Run `emailbud run enrich-leads --preview --max 10` to see which URLs will be hit.
2. Open 3–5 of those URLs in your browser. Do they look like real agency websites?
3. If more than half are wrong (personal blogs, parked domains, etc.), stop and clean the CSV first.
4. If URLs look good, move to Step 2.

### Step 2 — Run Enrichment

1. Run `emailbud run enrich-leads --max 100` to enrich a batch of up to 100 leads.
2. Watch the output for `FAIL` lines — note the error type for each.
3. Check the summary: enriched count, agency count, failed count.
4. If more than 10% failed in a single batch, stop and handle failures (Step 3) before continuing.
5. Never interrupt a running batch — partial writes can corrupt the CSV.

### Step 3 — Handle Failures

1. For each failed lead, check the error type:
   - **HTTP 404** — Try the domain root manually, retry once. If it still fails, mark `permanent_fail`.
   - **HTTP 403** — Skip permanently (server blocks crawlers).
   - **Timeout / DNS** — Retry in the next weekly batch.
   - **SSL error** — Try `http://` instead, retry monthly.
   - **Empty content** — Mark `enriched_success=true` with `enriched_description=empty`. The lead can still enter the pipeline without personalization.
2. Fix the URL in the CSV, then run `emailbud run enrich-leads --max 1` to retry that single lead.
3. Log every failure in the exception log.

### Step 4 — Qualify Leads

Once enrichment finishes, leads get scored and routed:

| Result | What happens |
|---|---|
| `enriched_success = "permanent_fail"` | Lead is disqualified. Does NOT enter sequence. |
| `enriched_success = "false"` | Goes on the retry list. Does NOT enter sequence yet. |
| `enriched_is_agency = "true"` + `fit_score ≥ 30` | **ICP Qualified** — enters the email sequence at Step 1. |
| Not an agency but has marketing service keywords | **Partial Match** — enters sequence at lower priority. |
| Not an agency and no marketing services | **Review Path** — you decide manually before it enters. |

**ICP tiers:**

| Tier | Criteria |
|---|---|
| Hot Lead | `enriched_is_agency = true` + at least 1 service + team size 2–10 |
| Warm Lead | Not agency but has marketing keywords (seo, ppc, social, content, email, analytics, branding, strategy) OR team size 11–25 |
| Skip | Not agency AND no marketing services — disqualified, do not email |

---

## Quick Reference

```
emailbud run enrich-leads --preview --max 10   # Preview URLs (no writes)
emailbud run enrich-leads --max 100            # Run enrichment batch
emailbud run rescore-leads                     # Recalculate fit + engagement scores
emailbud status                                # Check pipeline dashboard
emailbud lead <id>                             # Inspect a single lead
```

---

## What If Something Goes Wrong

| Situation | What to do |
|---|---|
| URL looks wrong for a specific lead | Fix the company name in the CSV manually, then re-run for that lead |
| All URLs are wrong | Clean email domains in the CSV first — don't run enrichment on bad data |
| HTTP 403 (blocked server) | Skip permanently. No retry will help. |
| Same lead fails every run | Open the URL in your browser. The URL is probably wrong in the CSV. |
| More than 30% failure rate on a fresh run | Stop. This is a network or data quality issue. Diagnose before continuing. |
| Empty description but the site is real | Mark `enriched=true`, `description=empty`. The lead can enter the pipeline without personalization copy. |
| Site comes back up after a timeout | Retry in the next weekly batch. |
| Batch was interrupted mid-run | Check the CSV for partial writes. Re-run the same batch — enrichment is idempotent per lead. |

---

## Key Decisions

1. **When to skip vs. retry a failed lead** — 403s and permanent_fail are final. Timeouts and DNS failures get one more shot next week. Use your judgment on edge cases.
2. **Partial match leads** — An agency that doesn't look like a perfect fit but has marketing services? You decide whether it enters the sequence or gets skipped.
3. **Batch size** — 100 is the default max. If the failure rate is climbing, drop to smaller batches (25–50) until data quality improves.
4. **Review Path leads** — These are leads where enrichment succeeded but the ICP fit is unclear. You make the call — Roberto won't send to them without your say-so.
5. **When to clean the CSV vs. push through** — If more than half the URLs in a preview are wrong, stop and fix the data. Don't waste enrichment runs on garbage in.

---

## Technical Reference

| Item | Value |
|---|---|
| Entry gate to sequence | `enriched_success = "true"` AND `fit_score >= 30` |
| Enrichment script | `email_bud/cli/enrich_leads.py` |
| Timezone enrichment | `email_bud/cli/enrich_timezones.py` |
| Rescore cron | Daily 1am EDT (`emailbud run rescore-leads`) |
| Data file | `email_bud/data/leads.csv` |
| CSV locking | `fcntl.flock(LOCK_EX)` — safe for concurrent writes |
| Row-level updates | `update_lead()` — one bad write can't corrupt the full CSV |
