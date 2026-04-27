"""
Tests for tracking pixel endpoints in webhooks.py.

These tests verify that /track/open/<lead_id> and /track/open?e= call
increment_lead_field directly (not handle_opened) for open recording.
"""
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

# Ensure project root on sys.path
project_root = Path(__file__).parent.parent.parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))


# ---------------------------------------------------------------------------
# Tests using Flask test client
# ---------------------------------------------------------------------------

@pytest.fixture
def app():
    """Create Flask test client with mocked data layer."""
    from email_bud.webhooks import app

    # Mock all data-layer functions before client creation
    with patch("email_bud.webhooks.get_lead_by_email") as mock_by_email, \
         patch("email_bud.webhooks.get_lead_by_id") as mock_by_id, \
         patch("email_bud.webhooks.increment_lead_field") as mock_increment, \
         patch("email_bud.webhooks._rescore_lead") as mock_rescore:
        mock_by_email.return_value = {"id": 42, "email": "lead@test.com", "first_opened_at": None}
        mock_by_id.return_value = {"id": 42, "email": "lead@test.com", "first_opened_at": None}
        app.config["TESTING"] = True
        with app.test_client() as client:
            yield {
                "client": client,
                "mock_by_email": mock_by_email,
                "mock_by_id": mock_by_id,
                "mock_increment": mock_increment,
                "mock_rescore": mock_rescore,
            }


class TestTrackOpenByLeadId:
    """Tests for /track/open/<lead_id> endpoint."""

    def test_returns_gif_pixel(self, app):
        """Endpoint returns a 1x1 transparent GIF."""
        client = app["client"]
        response = client.get("/track/open/42")
        assert response.status_code == 200
        assert response.content_type == "image/gif"
        assert response.data[:3] == b"GIF"  # GIF89a magic

    def test_calls_increment_lead_field_directly(self, app):
        """Calls increment_lead_field with 'open_count', not handle_opened."""
        client = app["client"]
        mock_incr = app["mock_increment"]

        client.get("/track/open/42")

        mock_incr.assert_called_once()
        # Positional: (lead_id, field); kwargs: last_opened_at, first_opened_at
        call_args = mock_incr.call_args
        assert call_args[0][0] == "42"   # lead_id positional
        assert call_args[0][1] == "open_count"  # field positional

    def test_does_not_call_handle_opened(self, app):
        """The pixel endpoint does NOT go through handle_opened."""
        client = app["client"]

        with patch("email_bud.webhooks.handle_opened") as mock_handle:
            client.get("/track/open/42")
            mock_handle.assert_not_called()

    def test_calls_rescore_after_increment(self, app):
        """_rescore_lead is called after recording the open."""
        client = app["client"]
        mock_rescore = app["mock_rescore"]

        client.get("/track/open/42")

        mock_rescore.assert_called_once_with("42")

    def test_returns_gif_when_lead_not_found(self, app):
        """Returns GIF even when lead_id doesn't exist (silent failure)."""
        app["mock_by_id"].return_value = None
        client = app["client"]
        response = client.get("/track/open/999")
        assert response.status_code == 200
        assert response.content_type == "image/gif"

    def test_increment_not_called_when_lead_not_found(self, app):
        """increment_lead_field not called for unknown lead."""
        app["mock_by_id"].return_value = None
        client = app["client"]
        mock_incr = app["mock_increment"]

        client.get("/track/open/999")

        mock_incr.assert_not_called()


class TestTrackOpenByEmail:
    """Tests for /track/open?e=<email> endpoint."""

    def test_returns_gif_pixel(self, app):
        """Endpoint returns a 1x1 transparent GIF."""
        client = app["client"]
        response = client.get("/track/open?e=test%40example.com")
        assert response.status_code == 200
        assert response.content_type == "image/gif"

    def test_calls_increment_lead_field_directly(self, app):
        """Calls increment_lead_field for matching lead, not handle_opened."""
        client = app["client"]
        mock_incr = app["mock_increment"]

        client.get("/track/open?e=test%40example.com")

        mock_incr.assert_called_once()
        call_args = mock_incr.call_args
        assert call_args[0][1] == "open_count"  # field positional arg

    def test_does_not_call_handle_opened(self, app):
        """The pixel endpoint does NOT go through handle_opened."""
        client = app["client"]

        with patch("email_bud.webhooks.handle_opened") as mock_handle:
            client.get("/track/open?e=test%40example.com")
            mock_handle.assert_not_called()

    def test_calls_rescore_after_increment(self, app):
        """_rescore_lead is called after recording the open."""
        client = app["client"]
        mock_rescore = app["mock_rescore"]

        client.get("/track/open?e=test%40example.com")

        mock_rescore.assert_called_once_with("42")

    def test_returns_gif_when_email_not_found(self, app):
        """Returns GIF even when email not found (silent failure)."""
        app["mock_by_email"].return_value = None
        client = app["client"]
        response = client.get("/track/open?e=unknown%40test.com")
        assert response.status_code == 200
        assert response.content_type == "image/gif"

    def test_increment_not_called_when_email_unknown(self, app):
        """increment_lead_field not called for unknown email."""
        app["mock_by_email"].return_value = None
        client = app["client"]
        mock_incr = app["mock_increment"]

        client.get("/track/open?e=unknown%40test.com")

        mock_incr.assert_not_called()
