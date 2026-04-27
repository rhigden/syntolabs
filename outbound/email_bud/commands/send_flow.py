import json
import logging
from datetime import datetime
from typing import Any
from rich.prompt import Confirm
from email_bud.data import get_all_leads, get_suppressed_emails, is_lead_due, update_lead
# NOTE: imports from email_bud.send and email_bud.lead_models are deferred
# to execute() to avoid import-time RuntimeError (RESEND_API_KEY check).
# get_due_leads() is safe to import without RESEND_API_KEY being set.
from email_bud.shared.base import is_dry_run
from rich.console import Console

console = Console()
logger = logging.getLogger(__name__)


def get_due_leads(all_leads: list[dict[str, Any]], max_results: int = 50) -> list[dict[str, Any]]:
    """Filter to leads due for their next email."""
    suppressed = get_suppressed_emails()
    due = []
    for lead in all_leads:
        email = lead.get("email", "")
        status = lead.get("status", "new")
        if not email:
            continue
        if status not in ("new", "sent"):
            continue
        if email.lower() in suppressed:
            continue
        if lead.get("enriched_success", "").lower() != "true":
            continue
        # Match send_drip.py gates: skip low-fit and closed-lost leads
        if lead.get("pipeline_stage", "").strip().lower() == "closed_lost":
            continue
        loss_reason = lead.get("loss_reason", "").strip().lower()
        if loss_reason in ("not_interested", "wrong_person", "bad_data"):
            continue
        # Fit score gate (same threshold as send_drip.py: FIT_SCORE_MIN = 30)
        from email_bud.data import calculate_fit_score as _calc_fit
        fit_score = _calc_fit(lead)
        if fit_score < 30:
            continue

        is_due, next_step = is_lead_due(lead)
        if not is_due:
            continue
        lead["next_step"] = next_step
        due.append(lead)

    return due[:max_results]


def discover(due: list[dict[str, Any]]) -> None:
    by_step: dict[int, int] = {s: 0 for s in range(1, 5)}
    for lead in due:
        s = lead.get("next_step", 1)
        by_step[s] = by_step.get(s, 0) + 1

    from email_bud.shared.formatter import make_sequence_progress
    console.print(f"\n[bold]Found [green]{len(due)}[/green] leads due for email.[/bold]")
    console.print(make_sequence_progress(by_step))
    console.print(f"\n[dim]DRY_RUN: {is_dry_run()}[/dim]")


def preview(due: list[dict[str, Any]], count: int = 5) -> None:
    from email_bud.templates import build_email
    console.print(f"\n[bold]PREVIEW (first {count} of {len(due)})[/bold]")
    for lead in due[:count]:
        step = lead.get("next_step", 1)
        content = build_email(step, lead)
        if content is None:
            console.print(f"\n[cyan]To:[/cyan] {lead.get('name', '')} <{lead['email']}>")
            console.print("[red]Could not build email (lead data issue)[/red]")
            continue
        console.print(f"\n[cyan]To:[/cyan] {lead.get('name', '')} <{lead['email']}>")
        console.print(f"[cyan]Company:[/cyan] {lead.get('company', '')}")
        console.print(f"[cyan]Step:[/cyan] {step}")
        console.print(f"[cyan]Subject:[/cyan] {content['subject']}")


def execute(due: list[dict[str, Any]]) -> None:
    # Deferred imports — only needed at execution time
    from email_bud.send import rate_limit_sleep, send_email
    from email_bud.templates import build_email, get_idempotency_key
    from email_bud.lead_models import parse_lead

    dry_run = is_dry_run()
    if dry_run:
        console.print("\n[yellow]DRY_RUN is ON — no emails will be sent[/yellow]")
        for lead in due:
            step = lead.get("next_step", 1)
            content = build_email(step, lead)
            if content is None:
                continue
            console.print(f"  [dim][DRY][/dim] {lead['email']} — {content['subject']}")
        return

    sent = 0
    errors = 0
    for i, lead in enumerate(due):
        step = lead.get("next_step", 1)
        email = lead.get("email", "")
        lead_model = parse_lead(lead)
        if lead_model is None:
            continue
        lead_id = lead_model.id
        idempotency_key = get_idempotency_key(lead_id, step)
        content = build_email(step, lead)
        if content is None:
            continue

        all_msg_ids_raw = lead.get("all_resend_message_ids", "")
        try:
            all_msg_ids = json.loads(all_msg_ids_raw) if all_msg_ids_raw else []
        except (ValueError, TypeError):
            all_msg_ids = []

        in_reply_to = lead.get("resend_message_id") if step > 1 else None

        try:
            result = send_email(
                to=email,
                subject=content["subject"],
                body=content["body"],
                idempotency_key=idempotency_key,
                in_reply_to=in_reply_to,
                references=all_msg_ids if all_msg_ids else None,
            )
            resend_id = result.get("id")
            if not resend_id:
                logger.error(f"No email ID returned for lead {lead_id}")
                errors += 1
                continue
            all_msg_ids.append(resend_id)
            new_status = "sequence_complete" if step == 4 else "sent"
            update_lead(
                str(lead_id),
                email_sequence_step=step,
                last_email_sent_at=datetime.now().isoformat(),
                resend_message_id=resend_id,
                all_resend_message_ids=json.dumps(all_msg_ids),
                status=new_status,
                subject_variant=content["subject"],
            )
            console.print(f"[green][SENT][/green] Step {step} to {email}")
            sent += 1
        except Exception as e:
            errors += 1
            logger.error(f"Send failed for lead {lead_id} ({email}): {e}")
            continue

        if i < len(due) - 1:
            rate_limit_sleep(120)

    console.print(f"\n[bold]Done.[/bold] Sent: {sent} | Errors: {errors}")


def run(args: Any) -> None:
    all_leads = get_all_leads()
    due = get_due_leads(all_leads, max_results=args.max)

    if not due:
        console.print("No leads due for email today.")
        return

    # STEP 1: Discover
    discover(due)
    if not Confirm.ask("Continue to preview?"):
        console.print("Aborted.")
        return

    # STEP 2: Preview
    preview(due, count=5)
    if not Confirm.ask(f"Send to all {len(due)} leads?"):
        console.print("Aborted.")
        return

    # STEP 3: Execute
    execute(due)
