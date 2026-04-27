"""Preview screen — browse upcoming emails with left/right arrow keys."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from rich.console import Console
from rich.panel import Panel
from rich.text import Text

from email_bud.commands.send_flow import get_due_leads
from email_bud.shared.formatter import make_lead_detail_panel
from email_bud.templates import build_email

if TYPE_CHECKING:
    from email_bud.shared.cache import DataCache


class PreviewScreen:
    """Browse upcoming emails in the sequence — read-only navigation.

    Shows leads that are mid-sequence (email_sequence_step > 0 and < 5).
    Navigation: left/right arrows to move between leads, q to go back.
    """

    __slots__ = ("_cache", "_step_filter", "_max_count", "_index", "_previews")

    def __init__(
        self, cache: "DataCache", step_filter: int | None = None, max_count: int = 100
    ) -> None:
        self._cache = cache
        self._step_filter = step_filter
        self._max_count = max_count
        self._index = 0
        self._previews: list[tuple[dict[str, Any], int, dict[str, Any] | None]] = (
            []
        )

    # ─── build preview list ───────────────────────────────────────────────────

    def _build_previews(self) -> None:
        all_leads = self._cache.leads
        due = get_due_leads(all_leads, max_results=self._max_count)
        self._previews = []
        for lead in due:
            step = lead.get("next_step", 1)
            if step > 5:
                continue
            if self._step_filter is not None and step != self._step_filter:
                continue
            content = build_email(step, lead)
            self._previews.append((lead, step, content))

    # ─── render ────────────────────────────────────────────────────────────────

    def render(self, console: Console) -> None:
        if not self._previews:
            self._build_previews()

        if not self._previews:
            console.print("[yellow]No leads due for email preview.[/yellow]")
            return

        lead, step, content = self._previews[self._index]

        # Header with position
        header = (
            f"\n[dim]Preview {self._index + 1}/{len(self._previews)}  "
            f"({lead.get('company', '?')})[/dim]\n"
        )
        console.print(header)

        # Lead identity + engagement summary via existing formatter
        panels = make_lead_detail_panel(lead)
        for p in panels:
            console.print(p)

        # Email content panel
        email_panel = self._render_email_panel(lead, step, content)
        console.print(email_panel)

    def _render_email_panel(
        self, lead: dict[str, Any], step: int, content: dict[str, Any] | None
    ) -> Panel:
        if content is None:
            body_text = Text("[red]Could not build email (lead data issue)[/red]")
        else:
            body_text = Text(content["body"])

        info = Text()
        info.append(f"To: ", style="cyan")
        info.append(f"{lead.get('name', '')} <{lead['email']}>\n")
        info.append(f"Company: ", style="cyan")
        info.append(f"{lead.get('company', '')}\n")
        info.append(f"Step: ", style="cyan")
        info.append(f"{step}\n")
        info.append(f"Subject: ", style="cyan")
        info.append(f"{content['subject'] if content else 'N/A'}")

        return Panel(
            info + Text("\n") + body_text,
            border_style="blue",
            title="[dim]← → navigate  q quit[/dim]",
            title_align="center",
        )

    # ─── key handling ─────────────────────────────────────────────────────────

    def handle_key(self, key: str) -> "None | str":
        if key == "q":
            return "pop"
        elif key == "left" and self._index > 0:
            self._index -= 1
        elif key == "right" and self._index < len(self._previews) - 1:
            self._index += 1
        return None
