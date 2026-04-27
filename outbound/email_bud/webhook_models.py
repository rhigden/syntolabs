"""Pydantic models for webhook payloads."""
from pydantic import BaseModel, Field, model_validator


class EmailEventData(BaseModel):
    """Nested data payload from Resend webhook events."""

    email: str | None = None
    from_: str | None = Field(default=None, alias="from")
    email_id: str | None = None
    message_id: str | None = None
    subject: str | None = None


class ResendWebhookPayload(BaseModel):
    """Validated model for incoming Resend webhook events.

    The top-level 'type' field holds the event type (e.g., 'email.bounced').
    The 'data' object contains the email address and other event-specific fields.
    """

    type: str | None = None
    data: EmailEventData = Field(default_factory=EmailEventData)

    @property
    def event_type(self) -> str | None:
        """Alias for type, the event type string."""
        return self.type

    @property
    def email(self) -> str | None:
        """Direct access to the email field nested inside data."""
        return self.data.email

    @model_validator(mode="after")
    def validate_email_present(self) -> "ResendWebhookPayload":
        """Raise ValueError if both email and from_ are missing in data payload."""
        if not self.data.email and not self.data.from_:
            raise ValueError("Webhook event missing 'email' in data payload")
        return self
