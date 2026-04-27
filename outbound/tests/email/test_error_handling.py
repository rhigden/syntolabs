# tests/email/test_error_handling.py
"""Tests for error handling in email_bud."""
import pytest

from email_bud.exceptions import (
    EmailOpsError,
    SendError,
    ValidationError,
)


class TestSendErrorChaining:
    """Verify SendError properly chains exceptions."""

    def test_send_error_chains_from_cause(self):
        """SendError raised with a cause should preserve the cause chain."""
        cause = ValueError("original error")
        err = SendError("send failed", cause=cause)

        assert err.cause is cause
        assert "send failed" in str(err)
        assert "original error" in str(err)

    def test_send_error_without_cause(self):
        """SendError raised without a cause should not have a cause."""
        err = SendError("simple error")

        assert err.cause is None
        assert "simple error" in str(err)

    def test_validation_error_chains_properly(self):
        """ValidationError should support exception chaining."""
        cause = Exception("validation failed")
        err = ValidationError("validation error", cause=cause)

        assert err.cause is cause


class TestWebhookSecretValidation:
    """Verify webhook signature functions return False when secret is missing."""

    def test_verify_signature_returns_false_when_secret_missing(self):
        """verify_signature should return False when RESEND_WEBHOOK_SECRET not set."""
        import os
        from email_bud import webhooks

        # Save original and clear secret
        orig = webhooks.RESEND_WEBHOOK_SECRET
        webhooks.RESEND_WEBHOOK_SECRET = ""
        try:
            result = webhooks.verify_signature("{}", {})
            assert result is False
        finally:
            webhooks.RESEND_WEBHOOK_SECRET = orig

    def test_verify_calendly_signature_returns_false_when_secret_missing(self):
        """verify_calendly_signature should return False when secret not set."""
        from email_bud import webhooks

        orig = webhooks.CALENDLY_WEBHOOK_SECRET
        webhooks.CALENDLY_WEBHOOK_SECRET = ""
        try:
            result = webhooks.verify_calendly_signature("{}", {})
            assert result is False
        finally:
            webhooks.CALENDLY_WEBHOOK_SECRET = orig
