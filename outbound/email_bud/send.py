import logging
import os
import time
import random
import uuid

import resend
from resend.exceptions import ResendError
from resend.exceptions import ValidationError as ResendValidationError
try:
    from resend.exceptions import RateLimitError as ResendRateLimitError
except ImportError:
    ResendRateLimitError = ResendError  # fallback for older resend versions

from email_bud.exceptions import EmailOpsError, SuppressedEmailError, SendError, ValidationError

_log = logging.getLogger(__name__)

RESEND_API_KEY = os.getenv("RESEND_API_KEY", "")
FROM_EMAIL = os.getenv(
    "FROM_EMAIL",
    "Rhigden from Syntolabs <rhigden@syntolabs.xyz>",  # display name improves deliverability
)
resend.api_key = RESEND_API_KEY


def _check_api_key() -> None:
    """Raise if RESEND_API_KEY is not set. Called lazily to avoid import errors in test."""
    if not RESEND_API_KEY:
        raise RuntimeError("RESEND_API_KEY environment variable is not set. Cannot send emails.")


def is_suppressed(email: str) -> bool:
    """Check if email is in suppression list."""
    from email_bud.data import get_suppressed_emails  # lazy to avoid circular import

    return email.lower() in get_suppressed_emails()


def send_email(
    to: str,
    subject: str,
    body: str,
    idempotency_key: str,
    in_reply_to: str | None = None,
    from_email: str | None = None,
    html_body: str | None = None,
    references: list[str] | None = None,
    message_id: str | None = None,
) -> dict[str, bool | str]:
    """Send a single email via Resend.

    Args:
        to: Recipient email address.
        subject: Email subject line.
        body: Plain-text email body.
        idempotency_key: Unique key for deduplication.
        in_reply_to: Message-ID to thread a reply.
        from_email: Override default sender.
        html_body: HTML alternative body.
        references: Message-ID chain for threading.
        message_id: Custom Message-ID header. If not provided, one is generated.
                     This is critical for email threading — Gmail uses Message-ID
                     to determine conversation threading.

    Returns:
        dict with 'id' (str) and 'success' (bool) on success.

    Raises:
        SuppressedEmailError: recipient is in suppression list.
        SendError: Resend API failed after retries.
        ValidationError: malformed request.
    """
    _check_api_key()  # ensure API key is available before attempting send
    if is_suppressed(to):
        raise SuppressedEmailError(f"Email {to} is suppressed, skipping")

    headers: dict[str, str] = {}
    # Gmail/Yahoo bulk sender compliance (Feb 2024 mandate)
    headers["List-Unsubscribe"] = "<mailto:unsubscribe@syntolabs.xyz?subject=unsubscribe>"
    headers["List-Unsubscribe-Post"] = "List-Unsubscribe=One-Click"
    # Set custom Message-ID for proper threading — use provided or generate stable ID
    headers["Message-ID"] = message_id or f"<{uuid.uuid4().hex}@syntolabs.xyz>"
    if in_reply_to:
        headers["In-Reply-To"] = in_reply_to
        if references:
            headers["References"] = " ".join(references)
        else:
            headers["References"] = in_reply_to

    params: resend.Emails.SendParams = {
        "from": from_email or FROM_EMAIL,
        "to": [to],
        "subject": subject,
        "text": body,
    }
    if html_body:
        params["html"] = html_body
    if headers:
        params["headers"] = headers

    options: resend.Emails.SendOptions = {
        "idempotency_key": idempotency_key,
    }

    for attempt in range(3):
        try:
            response = resend.Emails.send(params, options)
            if response and response.get("id"):
                return {
                    "id": response["id"],
                    "success": True,
                    "message_id": headers.get("Message-ID"),
                }
            raise SendError(f"No email ID returned from Resend: {response}")
        except ResendRateLimitError as e:
            # Rate limit — retry with backoff using the actual retry-after header if available
            wait_time = (2**attempt) * 2 + random.uniform(0, 1)
            retry_after = getattr(e, "headers", {}).get("retry-after")
            if retry_after:
                try:
                    wait_time = max(float(retry_after), 1.0)
                except (ValueError, TypeError):
                    pass
            _log.warning(f"[RATE LIMIT] attempt {attempt + 1}, waiting {wait_time:.1f}s: {e}")
            time.sleep(wait_time)
            continue
        except ResendValidationError as e:
            # Validation errors (400/422) — do not retry
            raise ValidationError(f"Validation error (will not retry): {e}") from e
        except ResendError as e:
            # Other Resend API errors (500, etc.) — retry up to once
            _log.warning(f"Resend API error (attempt {attempt + 1}): code={e.code} {e.message}")
            if attempt < 1 and str(e.code).startswith("5"):
                time.sleep(2)
                continue
            raise SendError(f"Send failed: code={e.code} {e.message}") from e
        except Exception as e:
            _log.warning(f"Unexpected error (attempt {attempt + 1}): {type(e).__name__}: {e}")
            if isinstance(e, EmailOpsError):
                raise
            raise SendError(f"Send failed after retries: {e}") from e

    raise SendError("Max retries exceeded")


def rate_limit_sleep(seconds: int = 120) -> None:
    """Apply rate limiting with exponential backoff jitter.

    Uses the same jitter strategy as send_email retry:
    random.uniform(seconds * 0.5, seconds * 1.5) for consistent behavior.
    """
    wait_time = random.uniform(seconds * 0.5, seconds * 1.5)
    time.sleep(wait_time)
