"""Shared data cache for the TUI shell.

All screens read from this cache exclusively.  The cache is refreshed
from the main TUI thread only.
"""

from __future__ import annotations

from email_bud.data import (
    get_all_leads as _get_all_leads,
    get_status_counts as _get_status_counts,
    get_recent_replies as _get_recent_replies,
)


class DataCache:
    """In-memory cache for CSV data.

    Properties return *copies* of the cached data so screens cannot mutate
    shared state.
    """

    def __init__(self) -> None:
        self._leads: list[dict[str, str]] = []
        self._status_counts: dict[str, int] = {}
        self._recent_replies: list[dict[str, str]] = []

    # ─── read access ──────────────────────────────────────────────────────────

    @property
    def leads(self) -> list[dict[str, str]]:
        return list(self._leads)

    @property
    def status_counts(self) -> dict[str, int]:
        return dict(self._status_counts)

    @property
    def recent_replies(self) -> list[dict[str, str]]:
        return list(self._recent_replies)

    # ─── snapshot ─────────────────────────────────────────────────────────────

    def snapshot(self) -> tuple[list[dict[str, str]], dict[str, int], list[dict[str, str]]]:
        """Return all cached data as a tuple.

        Call this once per render instead of accessing properties individually.
        """
        return (self._leads, self._status_counts, self._recent_replies)

    # ─── refresh ─────────────────────────────────────────────────────────────

    def refresh(self) -> None:
        """Re-load all data from disk."""
        self._leads = _get_all_leads()
        self._status_counts = _get_status_counts()
        self._recent_replies = _get_recent_replies()

    # ─── bulk initial load ───────────────────────────────────────────────────

    def load(self) -> None:
        """Load all data once on shell startup. Idempotent."""
        self.refresh()
