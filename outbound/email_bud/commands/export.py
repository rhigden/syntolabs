import csv
from typing import Any

from email_bud.data import get_all_leads
from rich.console import Console
from pathlib import Path

console = Console()


def run(args: Any) -> None:
    leads = get_all_leads()
    out_path = Path(__file__).parent.parent / "data/leads-exported.csv"
    with open(out_path, "w", newline="") as f:
        if leads:
            writer = csv.DictWriter(f, fieldnames=leads[0].keys(), quoting=csv.QUOTE_ALL)
            writer.writeheader()
            writer.writerows(leads)
    console.print(f"[green]Exported {len(leads)} leads to {out_path}[/green]")
