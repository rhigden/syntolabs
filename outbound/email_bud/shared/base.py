import os

def is_dry_run() -> bool:
    """Check DRY_RUN env var. Defaults to True (safe)."""
    return os.getenv("DRY_RUN", "true").lower() == "true"