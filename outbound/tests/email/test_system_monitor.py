"""
Tests for system_monitor.py checks and _send_alert via openclaw.
"""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

project_root = Path(__file__).parent.parent.parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))


class TestCheckWebhookLocal:
    """check_webhook_local() verifies localhost:5000/health."""

    @patch("urllib.request.urlopen")
    def test_returns_ok_on_healthy_response(self, mock_urlopen):
        from email_bud.cli.system_monitor import check_webhook_local

        mock_resp = MagicMock()
        mock_resp.read.return_value = json.dumps({"status": "ok"}).encode()
        mock_urlopen.return_value.__enter__ = MagicMock(return_value=mock_resp)
        mock_urlopen.return_value.__exit__ = MagicMock(return_value=None)

        ok, msg = check_webhook_local()
        assert ok is True
        assert "OK" in msg

    @patch("urllib.request.urlopen")
    def test_returns_fail_on_bad_status(self, mock_urlopen):
        from email_bud.cli.system_monitor import check_webhook_local

        mock_resp = MagicMock()
        mock_resp.read.return_value = json.dumps({"status": "degraded"}).encode()
        mock_urlopen.return_value.__enter__ = MagicMock(return_value=mock_resp)
        mock_urlopen.return_value.__exit__ = MagicMock(return_value=None)

        ok, msg = check_webhook_local()
        assert ok is False

    @patch("urllib.request.urlopen")
    def test_returns_fail_on_unreachable(self, mock_urlopen):
        from email_bud.cli.system_monitor import check_webhook_local
        import urllib.error

        mock_urlopen.side_effect = urllib.error.URLError("Connection refused")

        ok, msg = check_webhook_local()
        assert ok is False
        assert "unreachable" in msg


class TestCheckWebhookFunnel:
    """check_webhook_funnel() verifies TAILSCALE_FUNNEL_URL/health."""

    @patch("urllib.request.urlopen")
    def test_returns_ok_on_healthy_response(self, mock_urlopen):
        from email_bud.cli.system_monitor import check_webhook_funnel

        mock_resp = MagicMock()
        mock_resp.read.return_value = json.dumps({"status": "ok"}).encode()
        mock_urlopen.return_value.__enter__ = MagicMock(return_value=mock_resp)
        mock_urlopen.return_value.__exit__ = MagicMock(return_value=None)

        with patch("email_bud.cli.system_monitor.TAILSCALE_FUNNEL_URL", "https://example.com"):
            ok, msg = check_webhook_funnel()
        assert ok is True

    @patch("urllib.request.urlopen")
    def test_returns_fail_on_error(self, mock_urlopen):
        from email_bud.cli.system_monitor import check_webhook_funnel
        import urllib.error

        mock_urlopen.side_effect = urllib.error.URLError("timeout")

        with patch("email_bud.cli.system_monitor.TAILSCALE_FUNNEL_URL", "https://example.com"):
            ok, msg = check_webhook_funnel()
        assert ok is False
        assert "unreachable" in msg

    def test_skipped_when_url_not_set(self):
        from email_bud.cli.system_monitor import check_webhook_funnel

        with patch("email_bud.cli.system_monitor.TAILSCALE_FUNNEL_URL", ""):
            ok, msg = check_webhook_funnel()
        assert ok is True
        assert "not set" in msg


class TestCheckResendDomain:
    """check_resend_domain() verifies Resend domain open+click tracking enabled."""

    @patch("urllib.request.urlopen")
    def test_returns_ok_when_tracking_enabled(self, mock_urlopen):
        from email_bud.cli.system_monitor import check_resend_domain

        api_response = {
            "open_tracking": True,
            "click_tracking": True,
            "records": [{"name": "syntolabs.com", "type": "CNAME", "status": "verified"}],
        }
        mock_resp = MagicMock()
        mock_resp.read.return_value = json.dumps(api_response).encode()
        mock_urlopen.return_value.__enter__ = MagicMock(return_value=mock_resp)
        mock_urlopen.return_value.__exit__ = MagicMock(return_value=None)

        with patch("email_bud.cli.system_monitor.RESEND_API_KEY", "test_key"):
            ok, msg = check_resend_domain()
        assert ok is True
        assert "OK" in msg

    @patch("urllib.request.urlopen")
    def test_returns_fail_when_open_tracking_disabled(self, mock_urlopen):
        from email_bud.cli.system_monitor import check_resend_domain

        api_response = {
            "open_tracking": False,
            "click_tracking": True,
            "records": [],
        }
        mock_resp = MagicMock()
        mock_resp.read.return_value = json.dumps(api_response).encode()
        mock_urlopen.return_value.__enter__ = MagicMock(return_value=mock_resp)
        mock_urlopen.return_value.__exit__ = MagicMock(return_value=None)

        with patch("email_bud.cli.system_monitor.RESEND_API_KEY", "test_key"):
            ok, msg = check_resend_domain()
        assert ok is False
        assert "open_tracking DISABLED" in msg

    def test_returns_fail_when_api_key_missing(self):
        from email_bud.cli.system_monitor import check_resend_domain

        with patch("email_bud.cli.system_monitor.RESEND_API_KEY", ""):
            ok, msg = check_resend_domain()
        assert ok is False
        assert "not set" in msg


class TestSendAlert:
    """_send_alert() delivers alerts via openclaw system event."""

    @patch("shutil.which")
    @patch("subprocess.run")
    def test_sends_alert_via_openclaw(self, mock_run, mock_which):
        from email_bud.cli.system_monitor import _send_alert

        mock_which.return_value = "/usr/local/bin/openclaw"
        mock_run.return_value = MagicMock(returncode=0, stderr="")

        result = _send_alert("Test alert")

        assert result is True
        mock_run.assert_called_once()
        call_args = mock_run.call_args[0][0]
        assert "system" in call_args
        assert "event" in call_args
        assert "Test alert" in call_args

    @patch("shutil.which")
    def test_returns_false_when_openclaw_not_found(self, mock_which):
        from email_bud.cli.system_monitor import _send_alert

        mock_which.return_value = None

        result = _send_alert("Test alert")
        assert result is False

    @patch("shutil.which")
    @patch("subprocess.run")
    def test_returns_false_when_openclaw_fails(self, mock_run, mock_which):
        from email_bud.cli.system_monitor import _send_alert

        mock_which.return_value = "/usr/local/bin/openclaw"
        mock_run.return_value = MagicMock(returncode=1, stderr="rate limited")

        result = _send_alert("Test alert")
        assert result is False
