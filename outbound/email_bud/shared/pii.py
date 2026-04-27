"""PII masking utilities for log output."""


def mask_email(email: str) -> str:
    """Mask an email address for safe logging.
    
    Example: rhigden@syntolabs.xyz -> rh***@syn***.xyz
    """
    if not email or "@" not in email:
        return "***"
    local, domain = email.rsplit("@", 1)
    parts = domain.rsplit(".", 1)
    masked_local = local[:2] + "***" if len(local) > 2 else "***"
    if len(parts) == 2:
        masked_domain = parts[0][:3] + "***." + parts[1]
    else:
        masked_domain = domain[:3] + "***"
    return f"{masked_local}@{masked_domain}"


def mask_body(text: str, max_len: int = 30) -> str:
    """Truncate and redact email body content for logging."""
    if not text:
        return "[empty]"
    cleaned = text.replace("\n", " ").strip()[:max_len]
    return f"[{len(text)} chars]"
