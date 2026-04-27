import os

# Set dummy env vars BEFORE any other imports
os.environ.setdefault("RESEND_API_KEY", "test_resend_key_for_testing_only")
os.environ.setdefault("RESEND_WEBHOOK_SECRET", "test_webhook_secret")

import sys
from pathlib import Path
from unittest.mock import MagicMock

import pytest

# Ensure the project root is on sys.path so 'email_bud' package is found
project_root = Path(__file__).parent.parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

# ---------------------------------------------------------------------------
# Block the stdlib email shadow problem.
#
# send_flow.py imports "from email_bud.send import ..." which imports resend ->
# urllib3 -> stdlib email.errors.  The stdlib's urllib3 needs the stdlib email
# module, so we pre-inject fully-configured mock objects into sys.modules
# BEFORE any test code imports send_flow.  The mock email_bud.send and
# email_bud.data objects have all required attributes set explicitly so
# attribute-access (vs callable) patterns work correctly.
# ---------------------------------------------------------------------------

_mock_send = MagicMock()
_mock_send.load_suppressed = MagicMock()
_mock_send.rate_limit_sleep = MagicMock()
_mock_send.send_email = MagicMock(return_value={"id": "test_msg_123"})
_mock_send.is_suppressed = MagicMock(return_value=False)  # callable, returns bool

_mock_data = MagicMock()
_mock_data.get_all_leads = MagicMock(return_value=[])
_mock_data.get_suppressed_emails = MagicMock(return_value=[])
_mock_data.update_lead = MagicMock(return_value=True)
# Used by send_flow.get_due_leads — must return a real int for fit_score < 30 check
_mock_data.calculate_fit_score = MagicMock(return_value=50)

# is_lead_due side_effect: implement actual due-logic for test assertions
from email_bud.templates import STEP_DELAYS


def _is_lead_due_side_effect(lead: dict) -> tuple[bool, int]:
    from datetime import datetime, timezone

    now_utc = datetime.now(timezone.utc)
    try:
        step = int(lead.get("email_sequence_step") or 0)
    except (ValueError, TypeError):
        return (False, 0)
    if step == 0:
        return (True, 1)
    if step == -1:
        return (False, 0)
    last_sent = lead.get("last_email_sent_at")
    if not last_sent:
        return (False, 0)
    try:
        last_dt = datetime.fromisoformat(last_sent.replace("Z", "+00:00"))
        if last_dt.tzinfo is None:
            last_dt = last_dt.replace(tzinfo=timezone.utc)
        hours_elapsed = (now_utc - last_dt).total_seconds() / 3600
    except (ValueError, TypeError):
        return (False, 0)
    next_step = step + 1
    if next_step > 4:
        return (False, 0)
    delay_hours = STEP_DELAYS.get(next_step, 3) * 24
    return (hours_elapsed >= delay_hours, next_step)


_mock_data.is_lead_due = MagicMock(side_effect=_is_lead_due_side_effect)

# Pre-inject mocked modules — send_flow does "from email_bud.send import ..."
# and "from email_bud.data import ..." so these must be in sys.modules first.
sys.modules["email_bud.send"] = _mock_send
sys.modules["email_bud.data"] = _mock_data


# ---------------------------------------------------------------------------
# Fixtures with yield-based teardown to prevent mock state bleed between tests
# ---------------------------------------------------------------------------

@pytest.fixture
def mock_send():
    """Yield the pre-injected email_bud.send mock, reset is_suppressed after each test."""
    yield _mock_send
    # Teardown: reset is_suppressed.return_value to default False
    _mock_send.is_suppressed.return_value = False


@pytest.fixture
def mock_data():
    """Yield the pre-injected email_bud.data mock, reset state after each test."""
    yield _mock_data
    # Teardown: reset update_lead return_value to default True
    _mock_data.update_lead.return_value = True
