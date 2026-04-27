---
title: RevOps Playbook
date: 2026-04-02
tags:
  - revops
  - pipeline
  - lead-scoring
  - crm
  - metrics
aliases:
  - Revenue Operations
  - Sales Playbook
---

# RevOps Playbook

> [!abstract] Syntolabs Revenue Operations
> Consolidated pipeline, scoring, CRM, and metrics.

---

## 1. Pipeline Stages

| Stage | Entry | Exit | Owner | Avg. Time |
|-------|-------|------|-------|-----------|
| Lead | In CSV, step=0 | Email 1 sent | System | 0 days |
| MQL | Score 50+ or replies | Books audit | System → Rhigden | 3–5 days |
| SQL | Audit booked | Audit completed | Rhigden | 1–7 days |
| Opportunity | Audit completed | Proposal sent | Rhigden | 1–3 days |
| Proposal | Proposal sent | Closed Won/Lost | Rhigden | 3–14 days |
| Closed Won | Contract signed | — | — | — |
| Closed Lost | Declined | — | — | — |

### Stage Definitions

#### 1. Lead
**Definition:** Contact in CSV, awaiting first email.

| Field | Value |
|-------|-------|
| `email_sequence_step` | 0 |
| `status` | new |
| `fit_score` | Any |

**Entry:** New lead added to CSV  
**Exit:** First email sent → status = "sent", step = 1  
**Owner:** System (email/run.py)

---

#### 2. MQL (Marketing Qualified Lead)
**Definition:** Lead showing engagement signals or meeting score threshold.

| Field | Value |
|-------|-------|
| `email_sequence_step` | 1–5 |
| `status` | sent |
| `total_score` | 50+ OR replied |
| `mql_status` | warm/cool/hot |

**Entry:** Total score >= 50, OR replied to any email  
**Exit:** Books Ops Audit → move to SQL; Sequence complete (step 5, no reply) → archive; Bounce/Complaint → suppress  
**Owner:** System (auto-advance), Rhigden (manual intervention)

---

#### 3. SQL (Sales Qualified Lead)
**Definition:** Lead that has booked or completed an Ops Audit.

| Field | Value |
|-------|-------|
| `audit_booked_at` | ISO timestamp |
| `audit_completed_at` | ISO timestamp |
| `sql_status` | booked/completed/no-show |

**Entry:** Books Ops Audit (via Calendly link in email)  
**Exit:** Audit completed → move to Opportunity; No-show → follow-up within 24h, then archive  
**Owner:** Rhigden

**Required Fields:**
- `company_name`
- `company_size` (employees)
- `current_challenge`
- `budget_range`
- `timeline`

---

#### 4. Opportunity
**Definition:** Audit completed, proposal in development or sent.

| Field | Value |
|-------|-------|
| `opportunity_stage` | proposal_drafting/proposal_sent/negotiation |
| `proposal_sent_at` | ISO timestamp |
| `proposal_value` | Dollar amount |
| `decision_date` | Expected close date |

**Entry:** Ops Audit completed  
**Exit:** Proposal sent → proposal_sent; Closed Won → customer record; Closed Lost → loss reason; No response 14+ days → stale, recycled  
**Owner:** Rhigden

**Required Fields:**
- `proposal_value`
- `stakeholder_count`
- `decision_timeline`
- `competitors_mentioned`

---

#### 5. Proposal
**Definition:** Proposal sent, awaiting decision.

| Field | Value |
|-------|-------|
| `proposal_stage` | proposal_sent/negotiation/pending_review |
| `proposal_version` | v1, v2, etc. |
| `last_follow_up_at` | ISO timestamp |

**Entry:** Proposal sent to lead  
**Exit:** Customer accepts → Closed Won; Customer declines → Closed Lost; No response 14+ days → follow-up, then stale  
**Owner:** Rhigden

---

#### 6. Closed Won
**Definition:** Contract signed, customer acquired.

| Field | Value |
|-------|-------|
| `status` | customer |
| `closed_won_at` | ISO timestamp |
| `contract_value` | Total contract value |
| `modules_sold` | Which modules |
| `start_date` | Project start |

**Entry:** Contract signed and payment confirmed  
**Owner:** Rhigden / Customer Success

---

#### 7. Closed Lost
**Definition:** Lead did not convert.

| Field | Value |
|-------|-------|
| `status` | closed_lost |
| `closed_lost_at` | ISO timestamp |
| `loss_reason` | See below |
| `competitor` | If mentioned |

**Loss Reasons:**
- `no_budget` — Budget constraints
- `not_ready` — Timing not right
- `went_competitor` — Chose competitor
- `no_decision` — Decided not to proceed
- `no_response` — Stopped responding
- `not_a_fit` — Outside ICP

**Entry:** Lead explicitly declined or 30+ days no response

---

### Stage Transitions

```
CSV Import → Lead → Email Sent → MQL
                                   ↓
                            Books Audit → SQL
                                          ↓
                                   Audit Complete → Opportunity
                                                          ↓
                                                     Proposal Sent → Proposal
                                                                            ↓
                                                            Closed Won → Customer
                                                            Closed Lost → Archive
```

### Required Fields by Stage

| Stage | Required Fields |
|-------|-----------------|
| Lead | email, name, company |
| MQL | (auto-calculated scores) |
| SQL | company_size, current_challenge, budget_range, timeline |
| Opportunity | proposal_value, stakeholder_count, decision_timeline |
| Proposal | proposal_version, last_follow_up_at |
| Closed Won | contract_value, modules_sold, start_date |
| Closed Lost | loss_reason, competitor (if any) |

### Stale Deal Rules

| Stage | Stale After | Action |
|-------|-------------|--------|
| SQL | 7 days no audit booked | Follow-up #1 |
| SQL | 14 days no audit booked | Final follow-up, then archive |
| Opportunity | 14 days no proposal | Follow-up |
| Proposal | 14 days no response | Follow-up #1 |
| Proposal | 28 days no response | Final follow-up, then Closed Lost |

### Automation Triggers

| Trigger | Action |
|---------|--------|
| `status` → replied | Stop sequence, notify Rhigden, set `mql_status=hot` |
| `audit_booked_at` set | Move to SQL, notify Rhigden |
| `proposal_sent_at` set | Move to Proposal, create task for follow-up in 7 days |
| 14 days no response in Proposal | Create follow-up task for Rhigden |
| `status` → closed_won | Create customer record, trigger onboarding |

---

## 2. Lead Scoring

### Scoring Philosophy

Two dimensions: **Fit** (who they are) + **Engagement** (what they do).  
Neither alone is sufficient. Minimum threshold: **50 points** to qualify as MQL.

### Fit Score (Explicit)

| Attribute | Points | Criteria |
|-----------|--------|----------|
| **Company Size** | | |
| 2–10 employees | +30 | Matches ICP |
| 11–25 employees | +20 | Adjacent ICP |
| <2 or >25 | +0 | Outside ICP |
| **Revenue** | | |
| $500K–$3M ARR | +30 | Matches ICP |
| $300K–$500K or $3M–$5M | +15 | Adjacent |
| Outside range | +0 | Outside ICP |
| **Industry** | | |
| Marketing agency | +20 | Primary ICP |
| Lead gen / growth agency | +15 | Secondary ICP |
| Other | +0 | Outside ICP |
| **Role** | | |
| Founder / CEO | +20 | Decision maker |
| Partner / Co-founder | +15 | Influencer |
| VP / Director | +10 | Committee member |
| Manager / IC | +0 | Too junior |

**Fit Score Max: 100 points**

### Engagement Score (Implicit)

| Behavior | Points | Notes |
|----------|--------|-------|
| **Sequence Progress** | | |
| Reaches Step 1 | +10 | First contact |
| Reaches Step 2 | +15 | Still engaged after 3 days |
| Reaches Step 3 | +20 | Still engaged after 5 days |
| Reaches Step 4 | +25 | Still engaged after 8 days |
| Reaches Step 5 | +30 | Most committed |
| **Email Engagement** | | |
| Opens 1+ emails | +10 | Opened at least once |
| Opens 3+ emails | +15 | Strong engagement |
| Opens 5+ emails | +20 | Very engaged |
| Clicks any link | +20 | High intent signal |
| Clicks 3+ times | +30 | Very high intent |
| **Direct Response** | | |
| Replies (any) | +50 | Hot signal |
| Books Ops Audit | +100 | Converted |

**Engagement Score Max: 345 points** (245 without audit booking)

#### Data Sources
- Sequence progress: `email_sequence_step` in CSV
- Open tracking: `open_count` from Resend webhooks
- Click tracking: `click_count` from Resend webhooks
- Reply tracking: `status = replied`

### Negative Scoring (Disqualifiers)

| Signal | Points | Action |
|--------|--------|--------|
| Competitor domain | -50 | Suppress |
| Personal email (@gmail, etc.) | -20 | Lower priority |
| Bounce | -100 | Suppress, never retry |
| Complaint/Spam | -100 | Suppress, never retry |
| Unsubscribes | -100 | Suppress |
| Job title: intern, student | -30 | Suppress |

### MQL Threshold

| Score | Segment | Action |
|-------|---------|--------|
| **100+** | Hot | Immediate personal outreach |
| **70–99** | Warm | Priority sequence, personalized follow-up |
| **45–69** | Cool | Continue sequence, nurture |
| **25–44** | Cold | Standard sequence |
| **<25** | Suppress | Archive or remove |

### Fit Score Bonus: Clay Personalization

Leads enriched via Clay with a `personalized` field get a **+20 bonus** to the fit score (documented in `data.py:calculate_fit_score`). This reflects the research signal quality from Clay — a personalized opener indicates a well-researched lead, not a spray-and-pray target.

**To maintain this bonus:** Ensure `enrich_leads.py` runs to populate enrichment fields — the personalization is generated from enriched data at send time.

### Scoring Implementation

#### CSV Fields

```csv
fit_score,engagement_score,total_score,mql_status,pipeline_stage,
email_sequence_step,open_count,click_count,last_reply_at,
personalized (Clay enrichment bonus),audit_booked_at
```

#### Update Logic

Implemented in `email_bud/data.py`:
- `calculate_fit_score()` — company size, agency detection, role inference, Clay personalization bonus
- `calculate_engagement_score()` — sequence progress, opens, clicks, replies, audit booking
- `calculate_total_score()` — fit + engagement
- `get_mql_status()` — hot/warm/cool/cold thresholds
- `get_pipeline_stage()` — Lead/MQL/SQL/Opportunity/Closed Won/Lost

### MQL-to-SQL Handoff

| Trigger | SLA | Action |
|---------|-----|--------|
| Score 100+ | Immediate | Alert Rhigden, personal outreach within 4 hours |
| Score 75–99 | 24 hours | Add to priority follow-up queue |
| Score 50–74 | 48 hours | Continue sequence |
| Reply with interest | Immediate | Stop sequence, book audit |

### Quarterly Recalibration

Review closed-won and closed-lost deals to validate:
- Are fit attributes predicting actual customers?
- Are engagement thresholds correct?
- Any new signals to add?

**Deferred: Revenue scoring blocked** — no ARR data in CSV. Requires `enriched_arr` field captured by `scripts/enrich_leads.py` before revenue scoring can be implemented.

---

## 3. CRM Sync

**Status:** Active — Rhigden uses Excel on his laptop as the CRM  
**Last updated:** 2026-03-29

### Overview

The pipeline is tracked in **two systems** that stay in sync:

| System | What it holds |
|--------|--------------|
| `leads.csv` | Source of truth — all lead data, sequence state, scores |
| Excel / Google Sheets | Rhigden's working CRM — filterable pipeline board, manual notes, deal tracking |

The CSV is the canonical source. Excel is the view. Rhigden owns the Excel view manually; scripts update the CSV automatically.

### Workflow

```
Rhigden opens Excel
  → Imports leads_crm_export.csv (or opens directly)
  → Filters by Pipeline Stage / MQL Status / Score
  → Makes manual updates (notes, stage changes, deal value)
  → Saves back to leads_crm_export.csv (if tracking changes)
  → Merges changes back into leads.csv via export_crm.py
```

### Exporting to Excel

```bash
# Full export — all leads
python3 scripts/export_crm.py

# Only hot leads (score ≥ 100)
python3 scripts/export_crm.py --filter hot

# Only leads in the active sequence
python3 scripts/export_crm.py --filter in_sequence

# Leads awaiting a reply (action needed)
python3 scripts/export_crm.py --filter action_needed

# Open in Excel automatically
python3 scripts/export_crm.py --open
```

Exports to: `email_bud/data/leads_crm_export.csv`

### Excel Column Reference

| Column | What it is |
|--------|-----------|
| ID | Lead ID from CSV |
| Name | Full name |
| Email | Email address |
| Company | Company name |
| Status | New / In Sequence / Replied / Bounced / Suppressed / Customer |
| Pipeline Stage | Lead / MQL / SQL / Opportunity / Proposal / Closed Won / Closed Lost |
| MQL Status | Hot / Warm / Cool / Cold |
| Total Score | Fit + Engagement (max 445) |
| Fit Score | 0–100 |
| Engagement Score | 0–345 |
| Sequence Step | New / Step 1–5 / Opted Out |
| Last Email Sent | YYYY-MM-DD HH:MM |
| Last Reply | YYYY-MM-DD HH:MM |
| Awaiting Reply | Yes/No — our turn to reply |
| Website | Enriched |
| Services | Enriched |
| Team Size | Enriched |
| Is Agency | Yes/No |
| Enriched | Yes/No |
| Opens | Total open count |
| Clicks | Total click count |
| Last Opened | YYYY-MM-DD HH:MM |
| Last Clicked | YYYY-MM-DD HH:MM |
| Audit Booked | YYYY-MM-DD HH:MM if scheduled |
| Audit Done | Yes if completed |
| Reminder Sent | Yes if 24h reminder was sent |
| Proposal Sent | YYYY-MM-DD HH:MM if sent |
| Proposal Value | Deal value if quoted |
| Closed Won | Date if closed |
| Closed Lost | Date if lost |
| Loss Reason | not_interested / competitor / timing / budget / other |
| OOO Return Date | Date lead returns from OOO |
| Nurture Sent | Yes if nurture sequence sent |
| Welcome Step | Step of onboarding sequence (0–3) |
| Created | Date lead was added |
| Updated | Date lead was last modified |

### Recommended Excel Setup

1. Open `leads_crm_export.csv` in Excel — File → Open → select `email_bud/data/leads_crm_export.csv`
2. **Freeze top row:** View → Freeze Top Row
3. **Color-coding (Conditional Formatting)** on Pipeline Stage column:

| Stage | Color |
|-------|-------|
| Closed Won | Green fill |
| SQL | Blue fill |
| Proposal | Yellow fill |
| Opportunity | Orange fill |
| Closed Lost | Red fill |
| Lead / MQL | No fill |

4. **Add filters:** Select row 1 → Data → Filter → enables column-level sorting
5. **Suggested named views:**

| View name | Filter |
|-----------|--------|
| All Leads | No filter |
| Hot Leads | Total Score ≥ 100 |
| In Sequence | Status = In Sequence |
| Awaiting Reply | Awaiting Reply = Yes |
| This Week's Sends | Last Email Sent = this week |
| Replied | Status = Replied |
| Closed Won | Pipeline Stage = Closed Won |

6. **Pivot summary (optional):** Insert → Pivot Table

Suggested pivots:
- Pipeline Stage × MQL Status (count)
- Company (rows) × Total Score (values)
- Team Size × Engagement Score

### What Scripts Write to the CSV

| Script | What it writes |
|--------|---------------|
| `send_drip.py` | `email_sequence_step`, `last_email_sent_at`, `resend_message_id`, `all_resend_message_ids`, `awaiting_reply_from_us` |
| `reply_handler.py` | `status`, `last_reply_at`, `pipeline_stage`, `loss_reason`, `closed_lost_at`, `ooo_return_date` |
| `webhooks.py` | `audit_booked_at`, `pipeline_stage`, `audit_completed_at` |
| `audit_reminder.py` | `audit_reminder_sent_at` |
| `proposal_send.py` | `proposal_sent_at`, `pipeline_stage` |
| `proposal_followup.py` | `last_followup_sent_at`, `followup_count` |
| `stale_check.py` | `pipeline_stage` (cold_lead, closed_lost) |
| `nurture_cold_leads.py` | `nurture_sequence_sent`, `nurture_sequence_step` |
| `welcome_sequence.py` | `welcome_sequence_step` |

### Recommended Weekly Rhigden CRM Ritual

Every Monday morning:

```bash
# 1. Export fresh CRM view
python3 scripts/export_crm.py --filter hot

# 2. Review in Excel
# - Sort by Last Reply — follow up on stale replies
# - Sort by Pipeline Stage — flag stalled deals
# - Check Awaiting Reply = Yes — our turn to follow up
# - Check Closed Won — send welcome sequence

# 3. Make manual notes in Excel (notes column if added)

# 4. If you made changes in Excel you want in the CSV:
#    (manual merge — copy changed rows back to leads.csv or re-export)
```

### Adding a Notes Column (Optional)

1. Open `leads_crm_export.csv`
2. Add a column called **"Notes"** at the end
3. Save as `leads_crm_export.csv` (overwrite)
4. Notes will not persist to `leads.csv` — this is a one-way read

To make notes persist, they would need to be added as a CSV field and merged back. For now, notes stay in Excel only.

---

## 4. Metrics Dashboard

### Dashboard Philosophy

Three views:
1. **Marketing** — Lead volume, sequence performance, MQL rate
2. **Sales** — Pipeline value, stage conversion, velocity
3. **Executive** — Revenue, CAC, LTV:CAC, growth

### Core Metrics

#### Email Sequence Performance

| Metric | Definition | Target | Source |
|--------|------------|--------|--------|
| **Emails Sent** | Total emails delivered | Growing | Resend dashboard |
| **Delivery Rate** | Delivered / Sent | >95% | Resend |
| **Open Rate** | Opens / Delivered | >40% | Resend webhook |
| **Click Rate** | Clicks / Opens | >5% | Resend webhook |
| **Reply Rate** | Replies / Sent | >5% | Manual / webhook |
| **Sequence Completion** | Step 5 reached / Step 1 sent | >30% | CSV |
| **Opt-out Rate** | Unsubscribes / Sent | <1% | Resend |

#### Funnel Metrics

| Metric | Definition | Target | Current Baseline |
|--------|------------|--------|-------------------|
| **Leads → MQL** | MQLs / Total leads | 15–25% | TBD |
| **MQL → SQL** | SQLs / MQLs | 40–60% | TBD |
| **SQL → Opportunity** | Opps / SQLs | 60–80% | TBD |
| **Opportunity → Won** | Closed Won / Opps | 30–50% | TBD |
| **Overall Conversion** | Won / Total leads | 3–8% | TBD |

#### Revenue Metrics

| Metric | Definition | Target |
|--------|------------|--------|
| **Pipeline Value** | Sum of all open opportunities | Growing |
| **Weighted Pipeline** | Pipeline × win probability | >3x quota |
| **Average Deal Size** | Closed Won value / # deals | $5K–8K |
| **Sales Cycle** | First touch → Closed Won | 21–45 days |
| **Win Rate** | Closed Won / Total closed | 30–40% |

#### Efficiency Metrics

| Metric | Definition | Target |
|--------|------------|--------|
| **Speed to First Contact** | Lead created → Email 1 sent | <1 hour |
| **Speed to Reply** | Lead created → First reply | <5 days |
| **Speed to Audit** | Reply → Audit booked | <48 hours |
| **Audit Show Rate** | Audits completed / booked | >70% |
| **Proposal Turnaround** | Audit complete → Proposal sent | <24 hours |

### Dashboard Views

#### View 1: Marketing (Lead Flow)

**Location:** Google Sheets / CSV Report

```
┌─────────────────────────────────────────────────────────────┐
│ MARKETING PERFORMANCE                                       │
├─────────────────────────────────────────────────────────────┤
│ Total Leads:        902    │  New This Week:    +15       │
│ Emails Sent:         245    │  Sent This Week:   +45       │
│                                                                 │
│ SEQUENCE FUNNEL                                              │
│ ──────────────────────────────────────────────────────────── │
│ Step 1 (sent):        245    │ 100%                   │
│ Step 2 (sent):        180    │  73% of step 1         │
│ Step 3 (sent):        120    │  49% of step 1         │
│ Step 4 (sent):         85    │  35% of step 1         │
│ Step 5 (sent):         60    │  24% of step 1         │
│                                                                 │
│ ENGAGEMENT                                                   │
│ ──────────────────────────────────────────────────────────── │
│ Opened 1+ email:      195    │  80%                   │
│ Clicked:               35    │  14%                   │
│ Replied:               28    │  11%                   │
└─────────────────────────────────────────────────────────────┘
```

**Data Source:** `email_bud/data/leads.csv` + Resend webhooks

---

#### View 2: Sales (Pipeline)

**Location:** Google Sheets / CRM

```
┌─────────────────────────────────────────────────────────────┐
│ SALES PIPELINE                                              │
├─────────────────────────────────────────────────────────────┤
│ Total Pipeline:      $45,000    │  Weighted:    $22,500    │
│ Open Opportunities:    12        │  Avg Value:   $3,750     │
│                                                                 │
│ STAGE DISTRIBUTION                                           │
│ ──────────────────────────────────────────────────────────── │
│ SQL (booked):           5        │  $0                    │
│ Opportunity:             4        │  $18,000               │
│ Proposal Sent:           3        │  $27,000               │
│                                                                 │
│ CLOSED THIS MONTH                                            │
│ ──────────────────────────────────────────────────────────── │
│ Won:                 2 deals   │  $8,500                 │
│ Lost:                1 deal    │  $3,000                 │
│                                                                 │
│ CYCLE TIME                                                   │
│ ──────────────────────────────────────────────────────────── │
│ Avg Lead→Reply:        3.2 days                            │
│ Avg Reply→Audit:       1.5 days                             │
│ Avg Audit→Proposal:    0.5 days                             │
│ Total Sales Cycle:     5.2 days                             │
└─────────────────────────────────────────────────────────────┘
```

**Data Source:** CSV with stage fields / CRM

---

#### View 3: Executive (Revenue)

**Location:** Google Sheets

```
┌─────────────────────────────────────────────────────────────┐
│ EXECUTIVE DASHBOARD                      Mar 2026          │
├─────────────────────────────────────────────────────────────┤
│ REVENUE                                                      │
│ ──────────────────────────────────────────────────────────── │
│ MRR:                  $0           │  Target:    $5,000     │
│ New Customers:         0           │  Target:    1-2        │
│ Pipeline Coverage:     0x          │  Target:    3x          │
│                                                                 │
│ GROWTH METRICS                                               │
│ ──────────────────────────────────────────────────────────── │
│ Leads This Month:         902    │  Target:    500+        │
│ Conversion Rate:          0%     │  Target:    3%          │
│ Avg Deal Size:            $0     │  Target:    $5,500       │
│                                                                 │
│ FORECAST                                                     │
│ ──────────────────────────────────────────────────────────── │
│ Best Case:              $27,000  │  If all open deals close│
│ Expected:               $13,500  │  50% weighted           │
│ Commit:                 $8,500   │  Only sure things       │
│                                                                 │
│ GOAL PROGRESS                                                │
│ ──────────────────────────────────────────────────────────── │
│ March Target:           $5,000    │  Current:    $0         │
│ % to Goal:              0%       │  On Track:   NO         │
└─────────────────────────────────────────────────────────────┘
```

### Data Collection

#### Daily Tracking (Automated)

| Action | Frequency | Tool |
|--------|-----------|------|
| Export Resend events | Daily | Resend API |
| Update lead scores | Daily | Python script |
| Refresh funnel metrics | Daily | CSV analysis |
| Sync to Google Sheets | Daily | API |
| Lead enrichment | Weekly | `scripts/enrich_leads_simple.py` |

#### Weekly Review

| Metric | Who | When |
|--------|-----|------|
| Email performance | Rhigden | Monday |
| Pipeline review | Rhigden | Friday |
| Forecast update | Rhigden | Friday |
| Lead enrichment | Weekly | `scripts/enrich_leads_simple.py --max 100` |

### Current Data State

| Metric | Value |
|--------|-------|
| Leads enriched | 355 |
| Crawl success rate | 87% |
| Marketing agencies found | 111 |

#### CSV Fields

| Category | Fields |
|----------|--------|
| Core | id, email, name, company, status, email_sequence_step |
| Scoring | fit_score, engagement_score, total_score, mql_status |
| Tracking | open_count, click_count, last_opened_at, last_clicked_at |
| Enrichment | enriched_website, enriched_description, enriched_is_agency, enriched_services |

### Implementation

#### Quick Start: Google Sheets

1. Create "Syntolabs Metrics" spreadsheet
2. Sheet 1: Raw Data (import CSV)
3. Sheet 2: Email Funnel (formulas)
4. Sheet 3: Pipeline (manual entry)
5. Sheet 4: Dashboard (charts)

#### Script: Metrics Export

```python
# scripts/metrics_export.py
import csv
from collections import defaultdict

def get_funnel_metrics():
    leads = load_csv("email_bud/data/leads.csv")
    funnel = defaultdict(int)
    engagement = {"opened": 0, "clicked": 0, "replied": 0}

    for lead in leads:
        step = int(lead.get("email_sequence_step", 0))
        status = lead.get("status", "")

        if status == "sent" and step >= 1:
            funnel[step] += 1
        if status == "replied":
            engagement["replied"] += 1

    return funnel, engagement

def print_dashboard():
    funnel, eng = get_funnel_metrics()
    print("FUNNEL")
    print(f"Step 1: {funnel.get(1, 0)}")
    # ...
```

### Targets by Month 1

| Metric | Month 1 Target |
|--------|-----------------|
| Leads contacted | 500 |
| Replies | 25 (5%) |
| Ops Audits booked | 10 |
| Proposals sent | 8 |
| Customers | 2 |
| Revenue | $5,000 |