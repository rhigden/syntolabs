---
title: Client Reporting
date: 2026-04-02
tags:
  - sops
  - reporting
  - client-delivery
aliases:
  - Client Reports SOP
---

# 7. Client Reporting

Automates weekly branded marketing reports for agency clients — connects their ad accounts, builds a Looker Studio dashboard, and delivers a PDF every Friday at 9 AM.

---

## Big Picture

```
CLIENT SIGNS UP
       ↓
CONNECT DATA SOURCES
(GA4, Meta, LinkedIn, GSC, email)
       ↓
BUILD REPORT TEMPLATE
(branded Looker Studio dashboard)
       ↓
TEST REPORT (Wednesday)
(audit every section, fix issues)
       ↓
DELIVER REPORT (Friday 9 AM)
(PDF to client + account manager)
       ↓
MONITOR + FIX WEEKLY
(flag anomalies, log exceptions)
       ↓
ROBERTO HEALTH-CHECKS (Wednesday)
(client_report_monitor runs automatically)
```

---

## Who's Doing What

| Roberto handles | You handle |
|---|---|
| Runs `client_report_monitor` every Wednesday — flags broken connectors or missing data | Collects platform access credentials from each client |
| Creates CRM tasks (PIPELINE_ALERT, urgent) when a report config is unhealthy | Authorizes Looker Studio connectors with service account |
| Sends alerts when a report didn't fire or data looks wrong | Applies client branding (logo, colors, font) to template |
| Tracks delivery status across all clients via `--all` flag | Writes the 3 recommendations section each week |
| Logs exceptions automatically | Reviews test report every Wednesday before Friday send |
| Can trigger `client_report_delivery --all` to send every active report at once | Makes the call on whether to send or hold a report |

---

## Step-by-Step Procedure

### 1. Connect Data Sources

1. Ask the client for Admin/Owner-level **read access** to: GA4, Google Search Console, Meta Business Manager, LinkedIn Campaign Manager, email platform, and CRM (optional).
2. In Looker Studio, add each platform connector and authorize with the Syntolabs service account.
3. Preview data for each connector — confirm numbers are non-zero (or confirm campaigns were active in the last 30 days for Meta/LinkedIn).
4. Verify every connector returns live data before moving on.
5. Document connection status in client setup notes.

### 2. Configure Report Template

6. Set up 6 report sections: Executive Summary, Lead Flow, Campaign Performance, Website Performance, Search Performance, Recommendations.
7. Apply client branding: logo (top-left, max 200px PNG), primary/secondary brand colors, brand font, client name.
8. Configure calculated fields: `CTR = Clicks / Impressions`, `CPC = Spend / Clicks`, `ROAS = Revenue / Spend`.
9. Set every widget date range to "Last 7 days" via the report-level date range control — never hardcode dates.
10. Configure Friday 9 AM weekly delivery schedule in Looker Studio. PDF format. Recipients: client email + Syntolabs account manager.
11. Subject line format: `[Client Name] Weekly Report — [Friday Date]`.

### 3. Test and Approve

12. Every Wednesday: run the scheduled report or generate PDF manually.
13. Audit every section using the checklist below. If any item fails, fix before sending.
14. Send test report to Syntolabs team for internal sign-off.
15. Week 1 only: also send to client for their approval. Weeks 2+: send directly Friday morning if audit passes.

### 4. Monitor Weekly

16. Friday 9 AM: check inbox — email arrived, PDF attached, sent to all recipients.
17. Open report: confirm date range is "Last 7 days," GA4/Meta/LinkedIn/GSC data present, recommendations filled in.
18. Flag anomalies: any "No Data," any number 10x off from last week, any platform showing $0 when campaigns are running.
19. Log all exceptions in `7-client-reporting-exception-log.md` immediately.

---

## Quick Reference

```
# Run the 4-step client onboarding wizard
emailbud run client-reporting-setup

# Send one client's report
emailbud run client-report-delivery --client <client_id>

# Send ALL client reports at once
emailbud run client-report-delivery --all

# Wednesday health-check (runs automatically via cron)
emailbud run client-report-monitor

# Check system status including report configs
emailbud status
```

---

## What If Something Goes Wrong

| Situation | What to do |
|---|---|
| Report email didn't arrive by 9:15 AM | Force manual send: Looker Studio → Share → Export → PDF. Email it manually with apology subject line. |
| Connector shows "No Data" for a section | Do not send. Reconnect the connector (Step 1), re-export, send corrected version. |
| ROAS shows "Infinity" | Division by zero — add `IF(spend=0, 0, revenue/spend)` formula in Looker Studio. |
| Client doesn't have platform access | Stop. Ask client to request access from their platform admin. Don't proceed without it. |
| GA4 Property ID not found | Ask client: GA4 Admin → Property Settings → Property ID. |
| Meta ad account shows "No data" | Confirm account has active campaigns (paused = zeros). Confirm user has "Ads account access" not just "Page access." |
| LinkedIn connector not available | Use Windsor.ai (free up to 1,000 rows/month), Supermetrics, or manual CSV upload. Document as exception. |
| Report shows wrong date range | Fix date range control to "Last 7 days" explicitly. Check Looker Studio schedule settings. |
| Meta connector keeps failing every Friday | Permanent instability — reconnect with new authorization. |
| 3+ issues found in Wednesday test | Do not send Friday. Fix all issues Wed/Thu. Notify client of the delay. |
| Client requests bi-weekly or monthly | Weekly only in standard module. Bi-weekly/monthly is an upsell. Flag for Rhigden. |

---

## Key Decisions

1. **Send or hold?** If the Wednesday audit finds any section with "No Data" or numbers that are 10x off, hold the report. Fix it before Friday. A late report is better than a wrong report.

2. **GSC data lag is normal.** Google Search Console data lags 2–3 days. Thursday's report shows Wednesday's data at best. Add a lag note to the report footer — don't treat this as a bug.

3. **$0 spend — broken or just paused?** Before assuming a connector is broken, confirm with the client whether campaigns were actually active that week. Paused accounts return zeros — that's correct data, not missing data.

4. **Recommendations are never blank.** Always write exactly 3 recommendations. One per platform max. Each must name a specific campaign, page, or query and give one action. If it's too early to draw conclusions, use the template: "Too early to conclude — first 2 weeks of data."

5. **Week 1 needs client approval.** The first report goes to the client for sign-off before it becomes automatic. After that, if the Wednesday audit passes, Friday delivery is automatic.

---

## Audit Checklist

Run this every Wednesday before approving the Friday send:

| Section | Pass if |
|---|---|
| Executive Summary | Spend > $0 (or noted), ROAS shows a number, 3–5 bullets with specific numbers |
| Lead Flow | Funnel shows at least zeros (not blank), lead source chart has at least one bar |
| Campaign Performance | Meta/LinkedIn show spend > $0 OR "No active campaigns" note, CTR and CPC show values |
| Website Performance | Sessions > 0 OR "low traffic" note, bounce rate 0–100%, top 10 pages has at least one row |
| Search Performance | GSC Clicks > 0 OR lag note, queries table has at least one row, position 1–100 |
| Recommendations | Exactly 3, each names a specific campaign/page/query, each gives one action |

---

## Automation Schedule

| What | When | How |
|---|---|---|
| Wednesday health-check | Wed 10 AM | `client_report_monitor` cron — Roberto checks all configs |
| Test report generation | Wed 10 AM | Manual trigger or Looker Studio auto-schedule |
| Friday delivery | Fri 9 AM (client local) | Looker Studio scheduled delivery, PDF format |
| Exception logging | Same day | Any issue → `7-client-reporting-exception-log.md` |

---

## Scripts

| Script | Trigger | What it does |
|---|---|---|
| `email_bud/cli/client_reporting_setup.py` | Per-client | 4-step onboarding wizard |
| `email_bud/cli/client_report_delivery.py` | Per-client or `--all` | Fetches + renders + sends one or all reports |
| `email_bud/cli/client_report_monitor.py` | Cron (Wed) | Health-checks all client configs, creates PIPELINE_ALERT tasks |
