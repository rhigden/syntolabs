from typing import Any

from datetime import datetime

from email_bud.commands.lead import find_lead
from email_bud.data import update_lead
from email_bud.webhooks import _rescore_lead
from rich.console import Console

console = Console()


def run(args: Any) -> None:
    lead = find_lead(args.id)
    if not lead:
        console.print(f"[red]Lead {args.id} not found[/red]")
        return
    success = update_lead(
        args.id,
        email_sequence_step=-1,
        status="replied",
        last_reply_at=datetime.now().isoformat(),
    )
    if success:
        _rescore_lead(args.id)
        console.print(f"[green]Lead {args.id} marked as replied, sequence stopped[/green]")
    else:
        console.print(f"[red]Failed to update lead {args.id}[/red]")
