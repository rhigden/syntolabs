#!/usr/bin/env python3
"""
Metrics dashboard script.
Provides marketing, sales, and executive views of pipeline metrics.
"""

import csv
import sys
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

_root = str(Path(__file__).parent.parent.parent)
if _root not in sys.path:
    sys.path.insert(0, _root)

CSV_PATH = Path(__file__).parent.parent / "data/leads.csv"


def get_funnel_metrics() -> tuple[dict, dict]:
    """Get email sequence funnel metrics."""
    from email_bud.data import get_all_leads

    leads = get_all_leads()

    funnel: dict = defaultdict(int)
    engagement: dict = {"opened": 0, "clicked": 0, "replied": 0, "opted_out": 0}

    for lead in leads:
        step = int(lead.get("email_sequence_step") or 0)
        status = lead.get("status", "")

        if status == "new":
            funnel["new"] += 1
        elif status == "sent" and step >= 1:
            funnel[f"step_{step}"] += 1

        if status == "replied":
            engagement["replied"] += 1

    total_sent = sum(v for k, v in funnel.items() if k.startswith("step_"))
    funnel["total_sent"] = total_sent

    funnel["step_2_rate"] = (
        (funnel.get("step_2", 0) / total_sent) * 100 if total_sent > 0 else 0.0
    )
    funnel["step_3_rate"] = (
        (funnel.get("step_3", 0) / total_sent) * 100 if total_sent > 0 else 0.0
    )
    funnel["step_4_rate"] = (
        (funnel.get("step_4", 0) / total_sent) * 100 if total_sent > 0 else 0.0
    )
    funnel["step_5_rate"] = (
        (funnel.get("step_5", 0) / total_sent) * 100 if total_sent > 0 else 0.0
    )
    funnel["completion_rate"] = (
        (funnel.get("step_5", 0) / funnel.get("step_1", 1)) * 100
        if funnel.get("step_1", 0) > 0
        else 0.0
    )

    return funnel, engagement


def get_pipeline_metrics() -> dict:
    """Get pipeline stage metrics based on scoring model."""
    from email_bud.data import get_all_leads

    leads = get_all_leads()

    stages: dict = {
        "lead": 0,
        "mql": 0,
        "sql": 0,
        "opportunity": 0,
        "proposal": 0,
        "closed_won": 0,
        "closed_lost": 0,
    }

    mql_breakdown: dict = {"hot": 0, "warm": 0, "cool": 0, "cold": 0, "suppress": 0}
    scores: dict = {"fit": [], "engagement": [], "total": []}

    for lead in leads:
        status = lead.get("status", "new")

        # Pipeline stage
        stage_key = lead.get("pipeline_stage", "Lead").lower()
        if stage_key in stages:
            stages[stage_key] += 1
        elif lead.get("status") == "new":
            stages["lead"] += 1

        # MQL status breakdown
        mql_status = lead.get("mql_status", "cold")
        if mql_status in mql_breakdown:
            mql_breakdown[mql_status] += 1

        # Score tracking
        fit = int(lead.get("fit_score") or 0)
        eng = int(lead.get("engagement_score") or 0)
        total = int(lead.get("total_score") or 0)
        scores["fit"].append(fit)
        scores["engagement"].append(eng)
        scores["total"].append(total)

    # Calculate averages
    for key in scores:
        if scores[key]:
            stages[f"avg_{key}_score"] = sum(scores[key]) / len(scores[key])

    stages["mql_breakdown"] = mql_breakdown

    # Conversion rates
    total_leads = len(leads)
    if total_leads > 0:
        stages["mql_rate"] = (stages["mql"] / total_leads) * 100
        stages["sql_rate"] = (stages["sql"] / total_leads) * 100

    if stages["mql"] > 0:
        stages["sql_from_mql_rate"] = (stages["sql"] / stages["mql"]) * 100

    return stages


def get_velocity_metrics() -> dict:
    """Calculate time-based velocity metrics."""
    from email_bud.data import get_all_leads

    leads = get_all_leads()

    metrics = {
        "avg_first_contact_days": 0,
        "avg_reply_days": 0,
        "leads_this_week": 0,
        "leads_this_month": 0,
    }

    now = datetime.now()
    week_ago = now - timedelta(days=7)
    month_ago = now - timedelta(days=30)

    first_contact_times = []
    reply_times = []

    for lead in leads:
        # Count new leads
        created = lead.get("created_at") or lead.get("last_email_sent_at")
        if created:
            try:
                created_dt = datetime.fromisoformat(created.replace("Z", "+00:00"))
                if created_dt > week_ago:
                    metrics["leads_this_week"] += 1
                if created_dt > month_ago:
                    metrics["leads_this_month"] += 1
            except (ValueError, TypeError):
                pass

        # Time to first contact (last_email_sent_at - created)
        # Would need created_at field to calculate accurately

    return metrics


def print_marketing_view():
    """Print marketing metrics."""
    funnel, engagement = get_funnel_metrics()

    print("\n" + "=" * 60)
    print("MARKETING PERFORMANCE")
    print("=" * 60)
    print(f"  New Leads:          {funnel.get('new', 0)}")
    print(f"  Total Sent:         {funnel.get('total_sent', 0)}")
    print(f"\n  SEQUENCE FUNNEL")
    print(f"  {'-' * 40}")
    print(f"  Step 1:             {funnel.get('step_1', 0)}")
    print(
        f"  Step 2:             {funnel.get('step_2', 0)}  ({funnel.get('step_2_rate', 0):.1f}%)"
    )
    print(
        f"  Step 3:             {funnel.get('step_3', 0)}  ({funnel.get('step_3_rate', 0):.1f}%)"
    )
    print(
        f"  Step 4:             {funnel.get('step_4', 0)}  ({funnel.get('step_4_rate', 0):.1f}%)"
    )
    print(
        f"  Step 5:             {funnel.get('step_5', 0)}  ({funnel.get('step_5_rate', 0):.1f}%)"
    )
    print(f"\n  Completion Rate:    {funnel.get('completion_rate', 0):.1f}%")
    print(f"\n  ENGAGEMENT")
    print(f"  {'-' * 40}")
    print(f"  Replied:            {engagement['replied']}")
    if funnel.get("total_sent", 0) > 0:
        reply_rate = (engagement["replied"] / funnel["total_sent"]) * 100
        print(f"  Reply Rate:         {reply_rate:.1f}%")


def print_sales_view():
    """Print sales/pipeline metrics."""
    pipeline = get_pipeline_metrics()

    print("\n" + "=" * 60)
    print("SALES PIPELINE")
    print("=" * 60)
    print(f"  Leads:              {pipeline.get('lead', 0)}")
    print(f"  MQLs:               {pipeline.get('mql', 0)}")
    print(f"  SQLs:               {pipeline.get('sql', 0)}")
    print(f"  Opportunities:      {pipeline.get('opportunity', 0)}")
    print(f"  Proposals:          {pipeline.get('proposal', 0)}")
    print(f"  Closed Won:          {pipeline.get('closed_won', 0)}")
    print(f"  Closed Lost:         {pipeline.get('closed_lost', 0)}")
    print(f"\n  CONVERSION")
    print(f"  {'-' * 40}")
    print(f"  Lead → MQL:         {pipeline.get('mql_rate', 0):.1f}%")
    print(f"  MQL → SQL:          {pipeline.get('sql_from_mql_rate', 0):.1f}%")
    print(f"\n  MQL BREAKDOWN")
    print(f"  {'-' * 40}")
    mql_breakdown = pipeline.get("mql_breakdown", {})
    print(f"  Hot:                {mql_breakdown.get('hot', 0)}")
    print(f"  Warm:               {mql_breakdown.get('warm', 0)}")
    print(f"  Cool:               {mql_breakdown.get('cool', 0)}")
    print(f"  Cold:               {mql_breakdown.get('cold', 0)}")


def print_executive_view():
    """Print executive metrics."""
    funnel, _ = get_funnel_metrics()
    pipeline = get_pipeline_metrics()
    velocity = get_velocity_metrics()

    print("\n" + "=" * 60)
    print("EXECUTIVE DASHBOARD")
    print("=" * 60)
    print(f"  {datetime.now().strftime('%B %Y')}")
    print(f"\n  GROWTH")
    print(f"  {'-' * 40}")
    print(f"  Leads This Week:    {velocity.get('leads_this_week', 0)}")
    print(f"  Leads This Month:   {velocity.get('leads_this_month', 0)}")
    print(
        f"  Total Pipeline:     {pipeline.get('lead', 0) + pipeline.get('mql', 0) + pipeline.get('sql', 0)}"
    )
    print(f"\n  CONVERSION")
    print(f"  {'-' * 40}")
    print(f"  Overall MQL Rate:  {pipeline.get('mql_rate', 0):.1f}%")
    print(f"  Reply Rate:         {funnel.get('completion_rate', 0):.1f}%")
    print(f"\n  SCORING")
    print(f"  {'-' * 40}")
    print(f"  Avg Fit Score:      {pipeline.get('avg_fit_score', 0):.1f}")
    print(f"  Avg Engagement:     {pipeline.get('avg_engagement_score', 0):.1f}")
    print(f"  Avg Total Score:    {pipeline.get('avg_total_score', 0):.1f}")


def main():
    import argparse

    parser = argparse.ArgumentParser(description="Metrics dashboard")
    parser.add_argument(
        "--view", choices=["marketing", "sales", "executive", "all"], default="all"
    )
    args = parser.parse_args()

    if args.view == "marketing":
        print_marketing_view()
    elif args.view == "sales":
        print_sales_view()
    elif args.view == "executive":
        print_executive_view()
    else:
        print_marketing_view()
        print_sales_view()
        print_executive_view()


if __name__ == "__main__":
    main()
