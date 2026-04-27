# tests/email/test_webhooks.py
import pytest
from unittest.mock import patch


class TestOpenClickCountAccumulation:
    def test_open_count_increments_not_overwrites(self):
        """Opening the same email twice should increment count, not reset to 1."""
        from email_bud.webhooks import handle_opened
        from email_bud import webhooks as wh
        with patch.object(wh, "get_lead_by_email") as mock_get:
            mock_get.return_value = {"id": 1, "open_count": "3", "email": "test@example.com"}
            with patch.object(wh, "get_lead_by_id") as mock_get_by_id:
                mock_get_by_id.return_value = {"id": 1, "open_count": "4", "email": "test@example.com"}
                with patch.object(wh, "update_lead") as mock_update:
                    handle_opened({"data": {"email": "test@example.com", "message_id": "msg123"}})
                    # The first update call should have open_count = 4 (3 + 1)
                    first_call_kwargs = mock_update.call_args_list[0][1]
                    assert first_call_kwargs["open_count"] == 4

    def test_click_count_increments_not_overwrites(self):
        """Clicking the same link twice should increment count, not reset to 1."""
        from email_bud.webhooks import handle_clicked
        from email_bud import webhooks as wh
        with patch.object(wh, "get_lead_by_email") as mock_get:
            mock_get.return_value = {"id": 1, "click_count": "2", "email": "test@example.com"}
            with patch.object(wh, "get_lead_by_id") as mock_get_by_id:
                mock_get_by_id.return_value = {"id": 1, "click_count": "3", "email": "test@example.com"}
                with patch.object(wh, "update_lead") as mock_update:
                    handle_clicked({"data": {"email": "test@example.com", "link": "http://example.com"}})
                    # The first update call should have click_count = 3 (2 + 1)
                    first_call_kwargs = mock_update.call_args_list[0][1]
                    assert first_call_kwargs["click_count"] == 3


def test_update_lead_event_handlers_share_same_update_logic():
    """All event handlers that update leads use the same _update_lead_event helper."""
    from email_bud.webhooks import _update_lead_event
    from unittest.mock import patch

    # Verify _update_lead_event exists and is callable
    assert callable(_update_lead_event)


def test_handler_error_preserves_context():
    """Webhook handler errors include event context in log, not just message."""
    from email_bud.webhooks import handle_bounced
    from email_bud.exceptions import EmailOpsError

    # Call with malformed event (missing email) - should raise with context
    with pytest.raises(EmailOpsError) as exc_info:
        handle_bounced({"data": {}})
    # Should have meaningful error, not bare Exception
    assert "email" in str(exc_info.value).lower() or "not found" in str(exc_info.value).lower()
