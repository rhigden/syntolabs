"""LeadsScreen — paginated leads table with search and filtering."""

from __future__ import annotations

import sys
from dataclasses import dataclass, field
from typing import Any

from rich.console import Console

from email_bud.data import is_lead_due, update_lead
from email_bud.shared.cache import DataCache
from email_bud.shared.formatter import make_leads_table

@dataclass(slots=True)
class LeadsState:
    """UI selection state for LeadsScreen.

    NOTE: list fields would need field(default_factory=...). All current
    fields are immutable so plain defaults are safe with slots=True.
    """
    page: int = 1
    sort_key: str = "total_score"
    sort_dir: bool = False  # False = desc, True = asc
    selected_row: int = 0
    search_mode: bool = False
    search_query: str = ""
    filter_step: int | None = None
    filter_mql: str | None = None
    filter_pipeline: str | None = None
    filter_due: bool = False
    limit: int = 20
    flash_message: str = ""  # shown for one render cycle


def filter_leads(leads: list[dict[str, Any]],
                 step: int | None = None,
                 due: bool = False,
                 mql: str | None = None,
                 pipeline: str | None = None,
                 search_query: str | None = None,
                 sort: str = "total_score",
                 asc: bool = False) -> list[dict[str, Any]]:
    """Filter and sort leads list — logic migrated from commands/leads.py."""
    result = []

    for lead in leads:
        if lead.get("enriched_success", "").lower() != "true":
            continue
        if step is not None and int(lead.get("email_sequence_step") or 0) != step:
            continue
        if mql and lead.get("mql_status", "") != mql:
            continue
        if pipeline and lead.get("pipeline_stage", "") != pipeline:
            continue
        if due:
            is_due, _ = is_lead_due(lead)
            if not is_due:
                continue

        # Search filter
        if search_query:
            q = search_query.lower()
            name = lead.get("name", "").lower()
            company = lead.get("company", "").lower()
            if q not in name and q not in company:
                continue

        result.append(lead)

    # Sort
    sort_key = {
        "total_score": lambda l: l.get("total_score", 0),
        "fit": lambda l: l.get("fit_score", 0),
        "engagement": lambda l: l.get("engagement_score", 0),
        "recent": lambda l: l.get("last_email_sent_at", ""),
    }.get(sort, lambda l: l.get("total_score", 0))

    result.sort(key=sort_key, reverse=not asc)
    return result


def paginate(items: list[dict[str, Any]], page: int,
             per_page: int) -> tuple[list[dict[str, Any]], int]:
    total_pages = max(1, (len(items) + per_page - 1) // per_page)
    page = max(1, min(page, total_pages))
    start = (page - 1) * per_page
    return items[start:start + per_page], total_pages


class LeadsScreen:
    """Paginated leads table with search, sort, and action keys.

    Keys:
        ← / →     Previous / next page
        /         Activate search mode (type query, Enter to apply, Esc to cancel)
        i / enter  Inspect selected lead (push LeadDetailScreen)
        r          Mark selected lead as replied (status=replied, step=-1)
        s          Stop sequence for selected lead (step=-1)
        Esc        Cancel search mode
        q          Pop screen (handled by shell)
        R          Refresh cache
    """

    __slots__ = ("_cache", "_state", "_total_pages", "_filtered")

    def __init__(self, cache: DataCache,
                 initial_state: LeadsState | None = None) -> None:
        self._cache = cache
        self._state = initial_state or LeadsState()
        self._total_pages = 1
        self._filtered: list[dict[str, Any]] = []

    # ─── render ──────────────────────────────────────────────────────────────

    def render(self, console: Console) -> None:
        leads = self._cache.leads
        self._filtered = filter_leads(
            leads,
            step=self._state.filter_step,
            due=self._state.filter_due,
            mql=self._state.filter_mql,
            pipeline=self._state.filter_pipeline,
            search_query=self._state.search_query if self._state.search_mode else None,
            sort=self._state.sort_key,
            asc=self._state.sort_dir,
        )
        page_items, self._total_pages = paginate(
            self._filtered, self._state.page, self._state.limit
        )

        # Clamp selected row to current page size
        self._state.selected_row = max(
            0, min(self._state.selected_row, len(page_items) - 1)
        )

        # Build row data
        rows = [
            {
                "num": i + 1 + (self._state.page - 1) * self._state.limit,
                "name": l.get("name", ""),
                "company": l.get("company", ""),
                "fit": l.get("fit_score", 0),
                "eng": l.get("engagement_score", 0),
                "mql": l.get("mql_status", ""),
            }
            for i, l in enumerate(page_items)
        ]

        # Flash message
        if self._state.flash_message:
            console.print(f"[green]{self._state.flash_message}[/green]")
            self._state.flash_message = ""

        # Search input row
        if self._state.search_mode:
            console.print(
                f"\n[bold yellow]Search:[/bold yellow] {self._state.search_query}_"
            )

        # Page header
        filter_desc = self._filter_description()
        console.print(
            f"\n[dim]Page {self._state.page} of {self._total_pages}"
            f"  ·  {len(self._filtered)} leads{f'  ·  {filter_desc}' if filter_desc else ''}[/dim]"
        )

        if rows:
            table = make_leads_table(rows)
            console.print(table)

            # Selected row indicator
            if page_items:
                selected_lead = page_items[self._state.selected_row]
                console.print(
                    f"\n[dim]→ {selected_lead.get('name','?')}  |  "
                    f"{selected_lead.get('company','?')}  |  "
                    f"Step {selected_lead.get('email_sequence_step','?')}/5  |  "
                    f"MQL: {selected_lead.get('mql_status','?')}[/dim]"
                )
        else:
            console.print("\n[dim]No leads match the current filters.[/dim]")

        # Key hints
        console.print(
            "\n[dim]← → page  ·  / search  ·  i/↵ inspect  ·  "
            "r reply  ·  s stop  ·  Esc cancel  ·  q back[/dim]"
        )

    # ─── key handling ────────────────────────────────────────────────────────

    def handle_key(self, key: str) -> "LeadsScreen | None":
        # Handle search mode separately
        if self._state.search_mode:
            return self._handle_search_key(key)

        if key == "q":
            return "pop"  # type: ignore[return-value]

        if key == "left":
            if self._state.page > 1:
                self._state.page -= 1
                self._state.selected_row = 0
            return None

        if key == "right":
            if self._state.page < self._total_pages:
                self._state.page += 1
                self._state.selected_row = 0
            return None

        if key == "/":
            self._state.search_mode = True
            self._state.search_query = ""
            return None

        if key in ("enter", "i"):
            return self._inspect_selected()

        if key == "r":
            self._mark_replied_selected()
            return None

        if key == "s":
            self._stop_selected()
            return None

        if key == "escape":
            self._state.search_mode = False
            self._state.search_query = ""
            return None

        if key == "up":
            self._state.selected_row = max(0, self._state.selected_row - 1)
            return None

        if key == "down":
            self._state.selected_row = min(
                len(self._filtered) - 1, self._state.selected_row + 1
            )
            return None

        if key == "R":
            self._cache.refresh()
            return None

        return None

    def _handle_search_key(self, key: str) -> "LeadsScreen | None":
        """Handle keys while search input is active."""
        if key == "escape":
            self._state.search_mode = False
            self._state.search_query = ""
            return None

        if key == "enter":
            # Apply search (query already accumulated)
            self._state.search_mode = False
            self._state.page = 1
            self._state.selected_row = 0
            return None

        if key == "backspace":
            self._state.search_query = self._state.search_query[:-1]
            return None

        # Regular character — accumulate into search query
        if len(key) == 1:
            self._state.search_query += key
            return None

        # Any other key exits search mode without applying
        self._state.search_mode = False
        return None

    # ─── actions ─────────────────────────────────────────────────────────────

    def _inspect_selected(self) -> "LeadsScreen | None":
        """Push LeadDetailScreen for the currently selected lead."""
        if not self._filtered:
            return None
        page_items, _ = paginate(self._filtered, self._state.page, self._state.limit)
        if not page_items:
            return None
        lead = page_items[self._state.selected_row]
        from email_bud.shell.screens.lead import LeadDetailScreen
        return LeadDetailScreen(cache=self._cache, lead_id=int(lead["id"]))  # type: ignore[return-value]

    def _mark_replied_selected(self) -> None:
        """Mark the selected lead as replied."""
        page_items, _ = paginate(self._filtered, self._state.page, self._state.limit)
        if not page_items:
            return
        lead = page_items[self._state.selected_row]
        update_lead(str(lead["id"]), status="replied", email_sequence_step=-1)
        self._cache.refresh()
        self._state.flash_message = (
            f"[green]Marked {lead.get('name', 'lead')} as replied.[/green]"
        )

    def _stop_selected(self) -> None:
        """Stop the email sequence for the selected lead."""
        page_items, _ = paginate(self._filtered, self._state.page, self._state.limit)
        if not page_items:
            return
        lead = page_items[self._state.selected_row]
        update_lead(str(lead["id"]), email_sequence_step=-1)
        self._cache.refresh()
        self._state.flash_message = (
            f"[yellow]Stopped sequence for {lead.get('name', 'lead')}.[/yellow]"
        )

    # ─── helpers ────────────────────────────────────────────────────────────

    def _filter_description(self) -> str:
        """Human-readable description of active filters."""
        parts = []
        if self._state.filter_step is not None:
            parts.append(f"Step {self._state.filter_step}")
        if self._state.filter_due:
            parts.append("Due")
        if self._state.filter_mql:
            parts.append(f"MQL:{self._state.filter_mql}")
        if self._state.filter_pipeline:
            parts.append(f"Pipeline:{self._state.filter_pipeline}")
        if self._state.search_query:
            parts.append(f'Search:"{self._state.search_query}"')
        return "  ".join(parts)
