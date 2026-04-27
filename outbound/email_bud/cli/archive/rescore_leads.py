#!/usr/bin/env python3
"""Rescore all leads with the full lead-scoring.md model."""

from __future__ import annotations

import csv
import sys
from collections import Counter
from pathlib import Path

# Ensure we use the project venv
_VENV_PY = Path(__file__).parent.parent.parent / ".venv" / "bin" / "python3"
if _VENV_PY.exists() and sys.executable != str(_VENV_PY):
    import subprocess
    result = subprocess.run([str(_VENV_PY), __file__] + sys.argv[1:])
    raise SystemExit(result.returncode)

from dotenv import load_dotenv
load_dotenv(Path(__file__).parent.parent.parent / ".env")

_root = str(Path(__file__).parent.parent.parent)
if _root not in sys.path:
    sys.path.insert(0, _root)

from email_bud.data import (
    _save_csv,
    calculate_fit_score,
    calculate_engagement_score,
    get_mql_status,
    get_pipeline_stage,
)

CSV_PATH = Path(__file__).parent.parent / "data/leads.csv"


def main():
    with open(CSV_PATH, newline="") as _f:
        leads = list(csv.DictReader(_f))

    if not leads:
        print("No leads found — nothing to rescore.")
        return

    print(f"Rescoring {len(leads)} leads...")

    for lead in leads:
        # Initialize open/click counts for leads without email tracking data
        # (open_count/click_count come from email webhooks once those are registered)
        if "open_count" not in lead or lead["open_count"] == "":
            lead["open_count"] = "0"
        if "click_count" not in lead or lead["click_count"] == "":
            lead["click_count"] = "0"

        fit = calculate_fit_score(lead)
        eng = calculate_engagement_score(lead)
        total = fit + eng
        mql = get_mql_status({**lead, "fit_score": str(fit), "engagement_score": str(eng), "total_score": str(total)})
        stage = get_pipeline_stage({**lead, "fit_score": str(fit), "engagement_score": str(eng), "total_score": str(total)})
        lead["fit_score"] = str(fit)
        lead["engagement_score"] = str(eng)
        lead["total_score"] = str(total)
        lead["mql_status"] = mql
        lead["pipeline_stage"] = stage

    _save_csv(leads)

    mql_counts = Counter(l.get("mql_status") for l in leads)
    stage_counts = Counter(l.get("pipeline_stage") for l in leads)
    fit_avg = round(sum(int(l["fit_score"]) for l in leads) / len(leads), 1)
    print(f"Done. Avg fit={fit_avg}")
    print(f"MQL: {dict(mql_counts)}")
    print(f"Pipeline: {dict(stage_counts)}")


if __name__ == "__main__":
    main()
