"""Custom exceptions for email_bud."""


class EmailOpsError(Exception):
    """Base exception for all email_bud errors."""

    def __init__(self, message: str, cause: BaseException | None = None) -> None:
        self.cause = cause
        super().__init__(message)

    def __str__(self) -> str:
        if self.cause:
            return f"{self.args[0]}: {self.cause}"
        return str(self.args[0])


class SuppressedEmailError(EmailOpsError):
    """Raised when attempting to send to a suppressed email address."""
    ...


class SendError(EmailOpsError):
    """Raised when email sending fails after retries."""
    ...


class ValidationError(EmailOpsError):
    """Raised for invalid input or validation failures."""
    ...
