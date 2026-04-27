"""Screen implementations for the unified TUI shell."""

from __future__ import annotations

from email_bud.shell.screens.launcher import LauncherScreen
from email_bud.shell.screens.status import StatusScreen
from email_bud.shell.screens.leads import LeadsScreen
from email_bud.shell.screens.lead import LeadDetailScreen
from email_bud.shell.screens.preview import PreviewScreen
from email_bud.shell.screens.send_discover import SendDiscoverScreen
from email_bud.shell.screens.send_preview import SendPreviewScreen
from email_bud.shell.screens.send_execute import SendExecuteScreen
from email_bud.shell.screens.send_state import SendFlowState
from email_bud.shell.screens.metrics import MetricsScreen
from email_bud.shell.screens.enrich import EnrichScreen
from email_bud.shell.screens.export import ExportScreen

__all__ = [
    "LauncherScreen",
    "StatusScreen",
    "LeadsScreen",
    "LeadDetailScreen",
    "PreviewScreen",
    "SendDiscoverScreen",
    "SendPreviewScreen",
    "SendExecuteScreen",
    "SendFlowState",
    "MetricsScreen",
    "EnrichScreen",
    "ExportScreen",
]
