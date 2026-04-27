#!/usr/bin/env python3
"""
send_metrics_digest.py — Weekly pipeline health digest.

Pulls funnel, pipeline, and velocity metrics from metrics.py and emails
the executive summary to Rhigden.

Usage:
    python3 email_bud/cli/send_metrics_digest.py
    python3 email_bud/cli/send_metrics_digest.py --dry-run
    python3 email_bud/cli/send_metrics_digest.py --view all|marketing|sales|executive
"""

from __future__ import annotations

import argparse
import logging
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).parent.parent.parent / ".env")

ROOT = Path(__file__).parent.parent / "data"
_log = logging.getLogger("send_metrics_digest")
_log_file = ROOT / "metrics_digest.log"
_file_handler = logging.FileHandler(_log_file)
_file_handler.setFormatter(
    logging.Formatter("%(asctime)s [%(levelname)s] %(message)s")
)
_log.addHandler(_file_handler)
_log.addHandler(logging.StreamHandler())

DRY_RUN = os.getenv("DRY_RUN", "true").lower() in ("true", "1", "yes")


def _build_body() -> str:
    from email_bud.cli.metrics import (
        get_funnel_metrics,
        get_pipeline_metrics,
        get_velocity_metrics,
    )

    # Re-fetch to get fresh data
    funnel, _ = get_funnel_metrics()
    pipeline = get_pipeline_metrics()
    velocity = get_velocity_metrics()

    now = datetime.now().strftime("%B %d, %Y")

    lines = [
        f"Syntolabs Pipeline Digest — {now}",
        "",
        "=" * 50,
        "COLD OUTREACH FUNNEL",
        "=" * 50,
        f"  New Leads:          {funnel.get('new', 0)}",
        f"  Total Sent:         {funnel.get('total_sent', 0)}",
        "",
        f"  Step 1:             {funnel.get('step_1', 0)}",
        f"  Step 2:             {funnel.get('step_2', 0)}  ({funnel.get('step_2_rate', 0):.1f}%)",
        f"  Step 3:             {funnel.get('step_3', 0)}  ({funnel.get('step_3_rate', 0):.1f}%)",
        f"  Step 4:             {funnel.get('step_4', 0)}  ({funnel.get('step_4_rate', 0):.1f}%)",
        f"  Step 5:             {funnel.get('step_5', 0)}  ({funnel.get('step_5_rate', 0):.1f}%)",
        "",
        f"  Completion Rate:     {funnel.get('completion_rate', 0):.1f}%",
        "",
        "=" * 50,
        "SALES PIPELINE",
        "=" * 50,
        f"  Leads:              {pipeline.get('lead', 0)}",
        f"  MQLs:               {pipeline.get('mql', 0)}",
        f"  SQLs:               {pipeline.get('sql', 0)}",
        f"  Opportunities:      {pipeline.get('opportunity', 0)}",
        f"  Proposals:          {pipeline.get('proposal', 0)}",
        f"  Closed Won:         {pipeline.get('closed_won', 0)}",
        f"  Closed Lost:        {pipeline.get('closed_lost', 0)}",
        "",
        f"  MQL Rate:           {pipeline.get('mql_rate', 0):.1f}%",
        f"  MQL → SQL Rate:     {pipeline.get('sql_from_mql_rate', 0):.1f}%",
        "",
        "=" * 50,
        "MQL BREAKDOWN",
        "=" * 50,
    ]

    mql_breakdown = pipeline.get("mql_breakdown", {})
    for label in ("hot", "warm", "cool", "cold"):
        count = mql_breakdown.get(label, 0)
        lines.append(f"  {label.capitalize():<12} {count}")

    lines.extend(["", "=" * 50, "GROWTH", "=" * 50])
    lines.append(f"  Leads This Week:    {velocity.get('leads_this_week', 0)}")
    lines.append(f"  Leads This Month:   {velocity.get('leads_this_month', 0)}")

    total_pipeline = (
        pipeline.get("lead", 0)
        + pipeline.get("mql", 0)
        + pipeline.get("sql", 0)
    )
    lines.append(f"  Total Pipeline:     {total_pipeline}")

    lines.extend(["", "=" * 50, "SCORING", "=" * 50])
    lines.append(f"  Avg Fit Score:      {pipeline.get('avg_fit_score', 0):.1f}")
    lines.append(f"  Avg Engagement:     {pipeline.get('avg_engagement_score', 0):.1f}")
    lines.append(f"  Avg Total Score:    {pipeline.get('avg_total_score', 0):.1f}")

    lines.extend(["", "", "Reply to unsubscribe."])

    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="Send weekly metrics digest to Rhigden")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview email without sending",
    )
    parser.add_argument(
        "--view",
        choices=["all", "marketing", "sales", "executive"],
        default="all",
        help="Metrics view (default: all)",
    )
    parser.add_argument(
        "--to",
        type=str,
        default=os.getenv("RHIGDEN_EMAIL", "rhigden@syntolabs.xyz"),
        help="Delivery email address",
    )
    args = parser.parse_args()

    if args.dry_run:
        os.environ["DRY_RUN"] = "true"

    is_dry_run = args.dry_run or DRY_RUN

    now = datetime.now().strftime("%B %d, %Y")
    subject = f"Syntolabs Pipeline Digest — {now}"

    if is_dry_run:
        print("\n[DRY RUN] Would send metrics digest:")
        print(f"  To:      {args.to}")
        print(f"  Subject: {subject}")
        print()
        print(_build_body())
        return

    body = _build_body()

    try:
        from email_bud.send import send_email
        send_email(
            to=args.to,
            subject=subject,
            body=body,
            idempotency_key=f"metrics-digest-{datetime.now(timezone.utc).strftime('%Y-%m-%d')}",
        )
        _log.info(f"Metrics digest sent to {args.to}")
        print(f"\nMetrics digest sent to {args.to}")
    except Exception as e:
        _log.error(f"Failed to send metrics digest: {e}")
        print(f"\nError sending digest: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
