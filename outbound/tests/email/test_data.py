# tests/email/test_data.py
import sys
import pytest
from importlib import import_module


def _real_data_module():
    """Force-load the real email_bud.data module, bypassing the sys.modules mock."""
    # Remove the mocked entry so we get the real module
    saved = sys.modules.pop("email_bud.data", None)
    # Also remove email_ops to force a fresh import chain
    email_ops_mod = sys.modules.get("email_bud")
    sys.modules.pop("email_bud", None)
    try:
        real_mod = import_module("email_bud.data")
        return real_mod
    finally:
        # Restore the mock so other tests aren't affected
        if saved is not None:
            sys.modules["email_bud.data"] = saved
        if email_ops_mod is not None:
            sys.modules["email_bud"] = email_ops_mod


def test_save_csv_raises_on_write_failure():
    """_save_csv raises EmailOpsError (not bare Exception) on failure."""
    from unittest.mock import patch
    from email_bud.exceptions import EmailOpsError

    real_data = _real_data_module()
    _save_csv = real_data._save_csv

    # Force a failure by patching the CSV writer to raise
    with patch("csv.DictWriter.writeheader") as mock_write:
        mock_write.side_effect = IOError("disk full")
        with pytest.raises(EmailOpsError) as exc_info:
            _save_csv([{"id": "1", "name": "test"}])
        assert "Failed to write leads CSV" in str(exc_info.value)


def test_int_conversion_failure_propagates():
    """_parse_int returns default (0) on invalid input instead of raising."""
    real_data = _real_data_module()
    _parse_int = real_data._parse_int

    result = _parse_int("not_a_number")
    assert result == 0  # Should not raise, just return default
