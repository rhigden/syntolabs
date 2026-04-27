"""SendFlowState — shared state for the 3-step send flow screen stack."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class SendFlowState:
    """Immutable-ish state for the send flow.

    ``leads`` stores the full lead dicts that have been validated as due at
    the discover step.  Subsequent screens (preview, execute) read from this
    list rather than re-evaluating from cache, so the batch is stable even if
    the user presses R to refresh.
    """
    leads: list[dict[str, str]] = field(default_factory=list)
    max_leads: int = 50
    dry_run: bool = True
