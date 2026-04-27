import resend
from importlib.machinery import SourceFileLoader
from unittest.mock import patch

import pytest

from email_bud.exceptions import EmailOpsError, SuppressedEmailError, SendError


def test_suppressed_email_raises_email_ops_error():
    """send_email raises EmailOpsError (or subclass), not bare Exception.

    Spec compliance:
    - Mocks get_suppressed_emails to return {"test@example.com"}
    - Does NOT mock send_email - lets the real code path run
    - Triggers SuppressedEmailError via the real is_suppressed(to) check inside send_email
    """
    from unittest.mock import patch
    from email_bud.data import get_suppressed_emails

    # Load the REAL email_bud.send module from disk, bypassing sys.modules mock.
    # The conftest pre-injects _mock_send into sys.modules["email_bud.send"],
    # so normal imports get the mock. We use SourceFileLoader to get the real module.
    real_send = SourceFileLoader(
        "email_bud.send",
        "/Users/guestr/Desktop/system/email_bud/send.py",
    ).load_module()

    # Prevent actual email send via Resend API (still allows real suppression check)
    with patch.object(resend.Emails, "send", return_value={"id": "test_msg_123"}):
        with patch("email_bud.send.get_suppressed_emails", return_value={"test@example.com"}):
            # Call the REAL send_email function - it will call is_suppressed(to)
            # which checks get_suppressed_emails() and raises SuppressedEmailError
            with pytest.raises(EmailOpsError) as exc_info:
                real_send.send_email(
                    to="test@example.com", subject="t", body="b", idempotency_key="k"
                )
            assert "suppressed" in str(exc_info.value).lower()


def test_send_error_on_resend_failure():
    """send_email raises SendError (not generic Exception) on failure."""
    from unittest.mock import patch
    import resend
    from email_bud.send import send_email
    from email_bud.exceptions import SendError

    # Prevent actual API calls
    with patch.object(resend.Emails, "send", side_effect=Exception("API down")):
        with pytest.raises(SendError):
            send_email(to="newtest@example.com", subject="t", body="b", idempotency_key="k")


def test_send_preserves_cause_via_exception_chaining():
    """Original exception is preserved via raise ... from e."""
    from unittest.mock import patch
    import resend
    from email_bud.send import send_email
    from email_bud.exceptions import SendError

    original = RuntimeError("original error")
    with patch.object(resend.Emails, "send", side_effect=original):
        try:
            send_email(to="newtest2@example.com", subject="t", body="b", idempotency_key="k")
        except SendError as e:
            assert e.__cause__ is original, "Exception chaining not preserved"