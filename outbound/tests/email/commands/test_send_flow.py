"""
Integration tests for email/commands/send_flow.py.

All external dependencies (Resend API, CSV data) are pre-mocked in conftest.py
via sys.modules, so these tests run without hitting the network or the filesystem.
"""
import re
from datetime import datetime, timedelta
from io import StringIO
from unittest.mock import patch

from rich.console import Console

# Strip ANSI escape codes for assertion comparisons
_ansi_pattern = re.compile(r"\x1b\[[0-9;]*[a-zA-Z]")


def strip_ansi(s: str) -> str:
    return _ansi_pattern.sub("", s)


from email_bud.commands.send_flow import get_due_leads, discover, preview, execute


# ---------------------------------------------------------------------------
# Helper: make a base lead dict with required fields
# ---------------------------------------------------------------------------
def make_lead(
    *,
    id: int = 1,
    email: str = "lead@test.com",
    name: str = "Test Lead",
    company: str = "Test Co",
    status: str = "new",
    step: int = 0,
    enriched_success: str = "true",
    last_email_sent_at: str | None = None,
) -> dict:
    return {
        "id": id,
        "email": email,
        "name": name,
        "company": company,
        "status": status,
        "email_sequence_step": step,
        "enriched_success": enriched_success,
        "last_email_sent_at": last_email_sent_at,
        "resend_message_id": "",
        "all_resend_message_ids": "",
        "open_count": 0,
        "click_count": 0,
        "fit_score": 50,
        "engagement_score": 0,
        "total_score": 50,
        "mql_status": "cold",
        "pipeline_stage": "Lead",
    }


# ---------------------------------------------------------------------------
# get_due_leads() tests
# ---------------------------------------------------------------------------

def test_get_due_leads_respects_enrichment_gate():
    """Leads without enriched_success='true' must not be returned."""
    leads = [
        make_lead(id=1, email="a@test.com", step=0, enriched_success="true"),
        make_lead(id=2, email="b@test.com", step=0, enriched_success="false"),
        make_lead(id=3, email="c@test.com", step=0, enriched_success="TRUE"),
    ]
    result = get_due_leads(leads, max_results=10)
    emails = [l["email"] for l in result]
    assert "b@test.com" not in emails
    assert "a@test.com" in emails
    assert "c@test.com" in emails


def test_get_due_leads_respects_status_gate():
    """status must be 'new' or 'sent' — other statuses are filtered."""
    leads = [
        make_lead(id=1, email="a@test.com", status="new"),
        make_lead(id=2, email="b@test.com", status="sent"),
        make_lead(id=3, email="c@test.com", status="bounced"),
        make_lead(id=4, email="d@test.com", status="replied"),
        make_lead(id=5, email="e@test.com", status="customer"),
        make_lead(id=6, email="f@test.com", status="closed_lost"),
    ]
    result = get_due_leads(leads, max_results=50)
    emails = [l["email"] for l in result]
    assert "a@test.com" in emails   # new — allowed
    assert "b@test.com" in emails   # sent — allowed
    assert "c@test.com" not in emails  # bounced — filtered
    assert "d@test.com" not in emails  # replied — filtered
    assert "e@test.com" not in emails  # customer — filtered
    assert "f@test.com" not in emails  # closed_lost — filtered


def test_get_due_leads_respects_suppression(mock_data):
    """Suppressed leads must be filtered out."""
    mock_data.get_suppressed_emails.return_value = {"suppressed@test.com"}

    leads = [
        make_lead(id=1, email="suppressed@test.com", step=0),
    ]
    result = get_due_leads(leads, max_results=10)
    assert len(result) == 0


def test_get_due_leads_respects_stopped_step():
    """step=-1 (stopped) leads must not be returned."""
    leads = [
        make_lead(id=1, email="active@test.com", step=0),
        make_lead(id=2, email="stopped@test.com", step=-1),
    ]
    result = get_due_leads(leads, max_results=10)
    emails = [l["email"] for l in result]
    assert "active@test.com" in emails
    assert "stopped@test.com" not in emails


def test_get_due_leads_step0_is_due_immediately():
    """step=0 leads are due immediately with next_step=1."""
    leads = [
        make_lead(id=1, email="new@test.com", step=0),
    ]
    result = get_due_leads(leads, max_results=10)
    assert len(result) == 1
    assert result[0]["email"] == "new@test.com"
    assert result[0]["next_step"] == 1


def test_get_due_leads_step1_long_ago_is_due():
    """step=1 with last_sent > STEP_DELAYS[2]=3 days ago is due at step 2."""
    long_ago = (datetime.now() - timedelta(days=4)).isoformat()
    leads = [
        make_lead(id=1, email="ready@test.com", step=1, last_email_sent_at=long_ago),
    ]
    result = get_due_leads(leads, max_results=10)
    assert len(result) == 1
    assert result[0]["next_step"] == 2


def test_get_due_leads_step1_recently_is_not_due():
    """step=1 with last_sent < STEP_DELAYS[2]=3 days ago is NOT due."""
    recent = (datetime.now() - timedelta(days=1)).isoformat()
    leads = [
        make_lead(id=1, email="notready@test.com", step=1, last_email_sent_at=recent),
    ]
    result = get_due_leads(leads, max_results=10)
    assert len(result) == 0


def test_get_due_leads_step5_not_due():
    """step=5 leads are NOT due (next_step would be 6 > 5)."""
    long_ago = (datetime.now() - timedelta(days=10)).isoformat()
    leads = [
        make_lead(id=1, email="step5@test.com", step=5, last_email_sent_at=long_ago),
    ]
    result = get_due_leads(leads, max_results=10)
    assert len(result) == 0


def test_get_due_leads_respects_max_results():
    """Result must respect max_results limit."""
    leads = [
        make_lead(id=i, email=f"lead{i}@test.com", step=0)
        for i in range(1, 21)
    ]
    result = get_due_leads(leads, max_results=5)
    assert len(result) == 5


# ---------------------------------------------------------------------------
# discover() tests
# ---------------------------------------------------------------------------

def test_discover_prints_count_and_breakdown():
    """discover() prints due count and step breakdown."""
    from email_bud.commands import send_flow

    leads = [
        make_lead(id=1, email="a@test.com", step=0),
        make_lead(id=2, email="b@test.com", step=1, last_email_sent_at=(datetime.now() - timedelta(days=4)).isoformat()),
    ]
    due = get_due_leads(leads, max_results=50)

    string_io = StringIO()
    test_console = Console(file=string_io, force_terminal=True)
    with patch.object(send_flow, "console", test_console):
        discover(due)
    output = strip_ansi(string_io.getvalue())

    assert "Found" in output
    assert "2 leads due" in output
    assert "DRY_RUN" in output
    assert "Step 1" in output
    assert "Step 2" in output


# ---------------------------------------------------------------------------
# preview() tests
# ---------------------------------------------------------------------------

def test_preview_prints_lead_info():
    """preview() outputs name, company, email, step, subject for each lead."""
    from email_bud.commands import send_flow

    leads = [
        make_lead(id=1, email="preview@test.com", step=0),
    ]
    due = get_due_leads(leads, max_results=5)

    string_io = StringIO()
    test_console = Console(file=string_io, force_terminal=True)
    with patch.object(send_flow, "console", test_console):
        preview(due, count=5)
    output = strip_ansi(string_io.getvalue())

    assert "PREVIEW" in output
    assert "preview@test.com" in output
    assert "Step" in output
    assert "Test Lead" in output
    assert "Test Co" in output
    assert "5 hours on a proposal" in output


# ---------------------------------------------------------------------------
# execute() tests — DRY_RUN path
# ---------------------------------------------------------------------------

def test_execute_dry_run_does_not_call_send_email(mock_send, mock_data):
    """execute() with is_dry_run=True must NOT call send_email or update_lead."""
    from email_bud.commands import send_flow

    mock_send.send_email.reset_mock()
    mock_data.update_lead.reset_mock()

    leads = [
        make_lead(id=1, email="dry@test.com", step=0),
    ]

    string_io = StringIO()
    test_console = Console(file=string_io, force_terminal=True)

    # Patch is_dry_run to return True
    with patch("email_bud.commands.send_flow.is_dry_run", return_value=True):
        with patch.object(send_flow, "console", test_console):
            execute(leads)
        output = strip_ansi(string_io.getvalue())

    # Should print DRY message
    assert "DRY" in output or "dry" in output.lower()
    # Must NOT call send_email
    mock_send.send_email.assert_not_called()
    # Must NOT call update_lead
    mock_data.update_lead.assert_not_called()


def test_execute_non_dry_run_calls_send_email(mock_send, mock_data):
    """execute() with is_dry_run=False must call send_email and update_lead."""
    from email_bud.commands import send_flow

    mock_send.send_email.reset_mock()
    mock_send.send_email.return_value = {"id": "msg_123"}
    mock_data.update_lead.reset_mock()
    mock_data.update_lead.return_value = True

    leads = [
        make_lead(id=1, email="live@test.com", step=0),
    ]

    string_io = StringIO()
    test_console = Console(file=string_io, force_terminal=True)

    # Patch is_dry_run to return False
    with patch("email_bud.commands.send_flow.is_dry_run", return_value=False):
        with patch.object(send_flow, "console", test_console):
            execute(leads)
        output = strip_ansi(string_io.getvalue())

    # Should have called send_email once
    assert mock_send.send_email.call_count == 1
    # Verify send_email called with correct args
    send_call_kwargs = mock_send.send_email.call_args.kwargs
    assert send_call_kwargs["to"] == "live@test.com"
    assert send_call_kwargs["subject"] == "5 hours on a proposal"
    assert send_call_kwargs["idempotency_key"] == "step-1/lead-1"
    assert send_call_kwargs["in_reply_to"] is None
    assert send_call_kwargs["references"] is None
    # Should have called update_lead once
    assert mock_data.update_lead.call_count == 1
    # Verify update_lead called with correct args
    update_call_args = mock_data.update_lead.call_args
    assert update_call_args.args[0] == "1"  # lead_id as string
    update_call_kwargs = update_call_args.kwargs
    assert update_call_kwargs["email_sequence_step"] == 1
    assert update_call_kwargs["status"] == "sent"
    assert update_call_kwargs["resend_message_id"] == "msg_123"
    # Should print SENT
    assert "SENT" in output or "Done" in output


