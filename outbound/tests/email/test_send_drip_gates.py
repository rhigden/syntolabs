"""
Tests for send_drip.py pipeline coordination gate and MQL write.

Pipeline gate (line 490-491): allows lead/mql/sql (empty passes).
Fit score gate (line 486-487): FIT_SCORE_MIN = 30.
MQL write (line 680): update_lead called with pipeline_stage="MQL".
"""
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

# Ensure the project root is on sys.path
project_root = Path(__file__).parent.parent.parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

# ── Real is_lead_due from data.py, bypassing conftest mock ──
import importlib.util

_spec = importlib.util.spec_from_file_location(
    "_real_data",
    project_root / "email_bud" / "data.py",
)
_real_data_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_real_data_mod)
_real_is_lead_due = _real_data_mod.is_lead_due
_real_get_suppressed_emails = _real_data_mod.get_suppressed_emails
_real_calculate_fit_score = _real_data_mod.calculate_fit_score

from email_bud.cli.send_drip import _get_due_leads


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------

def make_lead(
    *,
    id: int = 1,
    email: str = "lead@test.com",
    step: int = 0,
    pipeline_stage: str = "Lead",
    fit_score: int = 50,
    enriched_success: str = "true",
    last_email_sent_at: datetime | None = None,
) -> dict:
    return {
        "id": id,
        "email": email,
        "name": "Test Lead",
        "company": "Test Co",
        "status": "new",
        "email_sequence_step": step,
        "pipeline_stage": pipeline_stage,
        "fit_score": fit_score,
        "enriched_success": enriched_success,
        "last_email_sent_at": last_email_sent_at.isoformat() if last_email_sent_at else None,
        "resend_message_id": "",
        "all_resend_message_ids": "",
        "open_count": 0,
        "click_count": 0,
        "engagement_score": 0,
        "total_score": fit_score,
    }


# ---------------------------------------------------------------------------
# Pipeline Coordination Gate tests
# ---------------------------------------------------------------------------

class TestPipelineGate:
    """Pipeline gate allows lead/mql/sql; empty passes; closed_lost/customer blocked."""

    @patch("email_bud.data.get_suppressed_emails", return_value=set())
    @patch("email_bud.data.is_lead_due", return_value=(True, 1))
    @patch("email_bud.data.calculate_fit_score", return_value=50)
    def test_pipeline_stage_lead_allowed(self, mock_fit, mock_due, mock_sup):
        """pipeline_stage='lead' passes the pipeline gate."""
        leads = [make_lead(id=1, email="a@test.com", step=0, pipeline_stage="lead")]
        result = _get_due_leads(leads, max_results=50)
        assert any(l["email"] == "a@test.com" for l in result)

    @patch("email_bud.data.get_suppressed_emails", return_value=set())
    @patch("email_bud.data.is_lead_due", return_value=(True, 1))
    @patch("email_bud.data.calculate_fit_score", return_value=50)
    def test_pipeline_stage_mql_allowed(self, mock_fit, mock_due, mock_sup):
        """pipeline_stage='mql' passes the pipeline gate."""
        leads = [make_lead(id=1, email="mql@test.com", step=0, pipeline_stage="mql")]
        result = _get_due_leads(leads, max_results=50)
        assert any(l["email"] == "mql@test.com" for l in result)

    @patch("email_bud.data.get_suppressed_emails", return_value=set())
    @patch("email_bud.data.is_lead_due", return_value=(True, 1))
    @patch("email_bud.data.calculate_fit_score", return_value=50)
    def test_pipeline_stage_sql_allowed(self, mock_fit, mock_due, mock_sup):
        """pipeline_stage='sql' passes the pipeline gate."""
        leads = [make_lead(id=1, email="sql@test.com", step=0, pipeline_stage="sql")]
        result = _get_due_leads(leads, max_results=50)
        assert any(l["email"] == "sql@test.com" for l in result)

    @patch("email_bud.data.get_suppressed_emails", return_value=set())
    @patch("email_bud.data.is_lead_due", return_value=(True, 1))
    @patch("email_bud.data.calculate_fit_score", return_value=50)
    def test_pipeline_stage_closed_lost_blocked(self, mock_fit, mock_due, mock_sup):
        """pipeline_stage='closed_lost' is blocked by the closed_lost gate."""
        leads = [make_lead(id=1, email="lost@test.com", step=0, pipeline_stage="closed_lost")]
        result = _get_due_leads(leads, max_results=50)
        assert not any(l["email"] == "lost@test.com" for l in result)

    @patch("email_bud.data.get_suppressed_emails", return_value=set())
    @patch("email_bud.data.is_lead_due", return_value=(True, 1))
    @patch("email_bud.data.calculate_fit_score", return_value=50)
    def test_pipeline_stage_customer_blocked(self, mock_fit, mock_due, mock_sup):
        """pipeline_stage='customer' is blocked by the pipeline gate (not in allow-list)."""
        leads = [make_lead(id=1, email="cust@test.com", step=0, pipeline_stage="customer")]
        result = _get_due_leads(leads, max_results=50)
        assert not any(l["email"] == "cust@test.com" for l in result)

    @patch("email_bud.data.get_suppressed_emails", return_value=set())
    @patch("email_bud.data.is_lead_due", return_value=(True, 1))
    @patch("email_bud.data.calculate_fit_score", return_value=50)
    def test_pipeline_stage_empty_allowed(self, mock_fit, mock_due, mock_sup):
        """Empty pipeline_stage is allowed (condition is falsy, gate skipped)."""
        leads = [make_lead(id=1, email="empty@test.com", step=0, pipeline_stage="")]
        result = _get_due_leads(leads, max_results=50)
        assert any(l["email"] == "empty@test.com" for l in result)

    @patch("email_bud.data.get_suppressed_emails", return_value=set())
    @patch("email_bud.data.is_lead_due", return_value=(True, 1))
    @patch("email_bud.data.calculate_fit_score", return_value=29)
    def test_fit_score_29_blocked(self, mock_fit, mock_due, mock_sup):
        """Lead with fit_score=29 is blocked by the fit score gate (FIT_SCORE_MIN=30)."""
        leads = [make_lead(id=1, email="lowfit@test.com", step=0, fit_score=29)]
        result = _get_due_leads(leads, max_results=50)
        assert not any(l["email"] == "lowfit@test.com" for l in result)

    @patch("email_bud.data.get_suppressed_emails", return_value=set())
    @patch("email_bud.data.is_lead_due", return_value=(True, 1))
    @patch("email_bud.data.calculate_fit_score", return_value=30)
    def test_fit_score_30_allowed(self, mock_fit, mock_due, mock_sup):
        """Lead with fit_score=30 passes the fit score gate (>= 30)."""
        leads = [make_lead(id=1, email="fit@test.com", step=0, fit_score=30)]
        result = _get_due_leads(leads, max_results=50)
        assert any(l["email"] == "fit@test.com" for l in result)


# ---------------------------------------------------------------------------
# MQL Write test
# ---------------------------------------------------------------------------

class TestMQLWrite:
    """send_drip writes pipeline_stage='MQL' when advancing a lead (line 680)."""

    @patch("email_bud.cli.send_drip.get_all_leads")
    @patch("email_bud.send.send_email")
    @patch("email_bud.cli.send_drip.update_lead")
    @patch("email_bud.shared.base.is_dry_run", return_value=False)
    @patch("email_bud.data.calculate_fit_score", return_value=50)
    @patch("email_bud.data.is_lead_due", return_value=(True, 1))
    @patch("email_bud.data.get_suppressed_emails", return_value=set())
    def test_update_lead_sets_mql(
        self,
        mock_sup,
        mock_due,
        mock_fit,
        mock_dry,
        mock_update,
        mock_send,
        mock_all_leads,
    ):
        """send_drip.run() calls update_lead with pipeline_stage='MQL' on successful send."""
        from email_bud.cli.send_drip import run

        mock_send.return_value = {"id": "msg_123", "message_id": "<msg123@test>"}
        # Return a lead that passes all gates
        past = datetime.now(timezone.utc) - timedelta(days=3)
        lead = make_lead(
            id=1,
            email="newlead@test.com",
            step=0,
            pipeline_stage="Lead",
            fit_score=50,
            last_email_sent_at=past,
        )
        mock_all_leads.return_value = [lead]

        run(force_send_email="newlead@test.com")

        # Verify update_lead was called with pipeline_stage="MQL"
        mock_update.assert_called_once()
        call_kwargs = mock_update.call_args.kwargs
        assert call_kwargs.get("pipeline_stage") == "MQL", (
            f"Expected pipeline_stage='MQL', got {call_kwargs}"
        )
