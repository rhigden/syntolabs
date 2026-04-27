#!/usr/bin/env python3
"""Filter out non-B2B verticals from leads.csv by marking them suppressed."""

import csv
import re
from pathlib import Path

CSV_PATH = Path(__file__).resolve().parents[1] / "data" / "leads.csv"

# Vertical suppression rules: (category, [keyword patterns])
NON_B2B_VERTICALS = {
    "talent_representation": [
        r"nhp talent",
        r"agents club",
    ],
    "sports_entertainment": [
        r"horizon sports",
        r"cj labs",
    ],
    "recruitment_marketing": [
        r"seo for hire",
        r"c4 consulting",
        r"recruiting",
    ],
    "healthcare_marketing": [
        r"helvet",
        r"lucy healthcare",
        r"healthcare agency",
    ],
    "cannabis_advertising": [
        r"dank you",
        r"cannabis",
    ],
    "real_estate_marketing": [
        r"atypical",
        r"atypicalcompany",
        r"dialog group",
    ],
    "cpg_brand_advertising": [
        r"adadapted",
        r"sircle media",
        r"upswell",
    ],
    "crowdfunding": [
        r"agency 2\.0",
        r"crowdfunding",
    ],
}

# Company name + enriched_description fields to check
SEARCH_FIELDS = ["company", "enriched_company", "enriched_description", "enriched_services", "name"]


def matches_vertical(lead: dict) -> tuple[bool, str]:
    """Check if lead matches any non-B2B vertical. Returns (is_match, category)."""
    text = " ".join(lead.get(field, "").lower() for field in SEARCH_FIELDS)
    for category, patterns in NON_B2B_VERTICALS.items():
        for pattern in patterns:
            if re.search(pattern, text, re.IGNORECASE):
                return True, category
    return False, ""


def main():
    with open(CSV_PATH, "r", newline="") as f:
        reader = csv.DictReader(f)
        leads = list(reader)

    original_count = len(leads)
    suppressed_count = 0
    category_counts: dict[str, int] = {}

    for lead in leads:
        is_match, category = matches_vertical(lead)
        if is_match:
            lead["status"] = "suppressed"
            suppressed_count += 1
            category_counts[category] = category_counts.get(category, 0) + 1

    if suppressed_count == 0:
        print("No non-B2B verticals found.")
        return

    # Write back
    fieldnames = list(leads[0].keys()) if leads else []
    tmp = CSV_PATH.with_suffix(".csv.tmp")
    with open(tmp, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, quoting=csv.QUOTE_ALL)
        writer.writeheader()
        writer.writerows(leads)
    tmp.replace(CSV_PATH)

    print(f"=== SUPPRESSION REPORT ===")
    print(f"Total leads:       {original_count}")
    print(f"Leads suppressed: {suppressed_count}")
    print(f"Remaining:        {original_count - suppressed_count}")
    print()
    print("=== BY CATEGORY ===")
    for cat, count in sorted(category_counts.items(), key=lambda x: -x[1]):
        print(f"  {cat:.<40} {count}")


if __name__ == "__main__":
    main()
