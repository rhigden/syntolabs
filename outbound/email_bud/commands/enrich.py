import subprocess
from pathlib import Path
from typing import Any

from rich.console import Console

console = Console()

# Use venv Python to ensure crawl4ai and other dependencies are available
venv_python = Path(__file__).parent.parent.parent / ".venv" / "bin" / "python3"


def run(args: Any) -> None:
    console.print(f"\n[bold]Starting enrichment (max {args.max} leads)...[/bold]")
    result = subprocess.run(
        [str(venv_python), str(Path(__file__).parent.parent / "cli" / "enrich_leads.py"), "--max", str(args.max)],
    )
    if result.returncode == 0:
        console.print("[green]Enrichment complete.[/green]")
    else:
        console.print(f"[red]Enrichment failed (exit {result.returncode}).[/red]")
