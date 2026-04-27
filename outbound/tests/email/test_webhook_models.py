# tests/email/test_webhook_models.py
import pytest
from pydantic import ValidationError
from email_bud.webhook_models import ResendWebhookPayload


def test_valid_bounced_payload_parses():
    """A valid Resend bounced event parses into a Pydantic model."""
    # Resend payloads are nested: {type: str, data: {email: str}}
    payload = {"type": "email.bounced", "data": {"email": "test@example.com"}}
    model = ResendWebhookPayload(**payload)
    assert model.email == "test@example.com"
    assert model.event_type == "email.bounced"


def test_missing_email_raises_validation_error():
    """A payload with no email in data raises ValidationError."""
    with pytest.raises(ValidationError):
        ResendWebhookPayload(type="email.bounced", data={})
