# RevOps — Pipeline, CRM & Lead Scoring

## Lead Database

- **~678 leads** in `outbound/email_bud/data/leads.csv`
- **~364 ICP-fit** (agency=true, enriched_success=true, fit_score ≥ 50)
- Database cleaned Apr 2026: wrong verticals removed, enriched_is_agency bug fixed
- **4-step/14-day** cold email sequence via Resend
- Open tracking ACTIVE — HTML emails with Resend pixel
- CRM tasks in `outbound/email_bud/data/crm_tasks.json`

Check pipeline:

```bash
cd ~/Desktop/system/outbound && .venv/bin/python3 -c "from email_bud.crm_tasks import get_summary; print(get_summary())"
```

## CRM Tasks

CRM tasks in `outbound/email_bud/data/crm_tasks.json`

Task states:

- `NEW` — just created from inbound reply
- `REPLY_PROCESSED` — handled
- `QUALIFIED` — passed ICP check
- `MEETING_BOOKED` — Calendly booked
- `TRASH` — not a fit (recoverable)

## Entry Gate

Before Step 1: `enriched_success = "true"` AND `fit_score >= 30`

## Lead Scoring

Fit score thresholds:

- `fit_score >= 30` — entry gate for cold sequence
- `fit_score >= 50` — ICP-fit lead
- `agency = true` — confirmed marketing/lead gen agency
- `enriched_success = true` — has real company data

## Send Configuration

- **Days:** Tue–Thu only (isoweekday: 2,3,4). Never Mon, Fri, Sat, Sun.
- **Windows:** 8–10 AM and 3–5 PM local time (prospect TZ)
- **DAILY_CAP:** 100 emails
- **MAX_PER_RUN:** 50 emails

## Cron Schedule (Installed)

All jobs log to `outbound/email_bud/data/logs/`:

| Job               | UTC   | ET          | Frequency    |
| ----------------- | ----- | ----------- | ------------ |
| send_drip         | 13,15 | 9AM, 11AM   | Tue–Thu only |
| reply_handler     | \*/10 | every 10min | daily        |
| system_monitor    | 12,22 | 8AM, 6PM    | daily        |
| backup            | 4     | midnight    | daily        |
| rescore           | 10    | 6AM         | daily        |
| stale_check       | 11    | 7AM         | daily        |
| ooo_followup      | 14    | 10AM        | weekdays     |
| webhook_keepalive | \*/5  | every 5min  | daily        |

## Reply Classifier (12 categories)

1. NOT_INTERESTED
2. OUT_OF_OFFICE
3. WRONG_PERSON
4. REFERRAL
5. BOOKING_INTENT
6. ALREADY_HAS_SOMETHING
7. TOO_EXPENSIVE
8. NO_TIME
9. SEND_ME_INFO
10. QUESTION
11. AUTO_REPLY
12. UNCLEAR

Eval pass rate: 79%. SEQUENCE_REPLY is a meta-label, not standalone.
