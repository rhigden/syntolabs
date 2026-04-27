"""
Unit tests for email_bud/data.py is_lead_due().

Tests the UTC+hours comparison logic, timezone handling, boundary cases,
and step capping at 4.  Real code uses total_seconds()/3600 (not .days
truncation) and caps next_step at 4 (not 5).

IMPORTANT: conftest.py sets sys.modules["email_bud.data"] = _mock_data BEFORE
this module loads, so we must use importlib.util to load the real data.py
directly from disk, bypassing sys.modules contamination.
"""
import importlib.util
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

# ── Load REAL email_bud.data from disk, bypassing conftest's sys.modules污染 ──
_spec = importlib.util.spec_from_file_location(
    "_real_email_bud_data",
    Path(__file__).resolve().parents[2] / "email_bud" / "data.py",
)
_real_data = importlib.util.module_from_spec(_spec)
# Do NOT add to sys.modules — keep it isolated
_spec.loader.exec_module(_real_data)
is_lead_due = _real_data.is_lead_due


def make_lead(step: int, last_sent_at: datetime | str | None) -> dict:
    """Build a test lead dict. Accepts datetime (converted to isoformat str),
    string ISO, or None."""
    if last_sent_at is None:
        iso = None
    elif isinstance(last_sent_at, datetime):
        iso = last_sent_at.isoformat()
    else:
        iso = last_sent_at
    return {
        "id": 1,
        "email": "test@example.com",
        "email_sequence_step": step,
        "last_email_sent_at": iso,
    }


class TestIsLeadDueBasics:
    def test_step_0_returns_true_next_step_1(self):
        """step=0 leads are always due — next step is 1."""
        lead = make_lead(step=0, last_sent_at=None)
        is_due, next_step = is_lead_due(lead)
        assert is_due is True
        assert next_step == 1

    def test_step_minus_1_returns_not_due(self):
        """step=-1 means opted-out — never due."""
        lead = make_lead(step=-1, last_sent_at=datetime.now(timezone.utc))
        is_due, next_step = is_lead_due(lead)
        assert is_due is False
        assert next_step == 0

    def test_missing_step_returns_false(self):
        """Non-numeric step strings raise ValueError → not due."""
        for step in ["abc", "xyz"]:
            lead = {"id": 1, "email": "test@example.com", "email_sequence_step": step}
            is_due, next_step = is_lead_due(lead)
            assert is_due is False
            assert next_step == 0

    def test_empty_string_treated_as_step_0(self):
        """""Empty string is coerced to 0 → step 0 is always due."""
        lead = {"id": 1, "email": "test@example.com", "email_sequence_step": ""}
        is_due, next_step = is_lead_due(lead)
        assert is_due is True
        assert next_step == 1

    def test_none_step_treated_as_step_0(self):
        """None step is coerced to 0 → step 0 is always due."""
        lead = {"id": 1, "email": "test@example.com", "email_sequence_step": None}
        is_due, next_step = is_lead_due(lead)
        assert is_due is True
        assert next_step == 1

    def test_no_last_sent_at_returns_not_due(self):
        """Lead with no last_email_sent_at is not due (except step=0)."""
        lead = make_lead(step=1, last_sent_at=None)
        is_due, next_step = is_lead_due(lead)
        assert is_due is False
        assert next_step == 0


class TestStepCapping:
    """Real code caps next_step at 4 (not 5)."""

    def test_step_4_is_not_due_no_max_step(self):
        """step=4 cannot advance — sequence ends at step 4."""
        past = datetime.now(timezone.utc) - timedelta(days=30)
        lead = make_lead(step=4, last_sent_at=past)
        is_due, next_step = is_lead_due(lead)
        assert is_due is False
        assert next_step == 0

    def test_step_5_is_not_due(self):
        """step=5 is invalid — treated same as step 4 (cannot advance)."""
        past = datetime.now(timezone.utc) - timedelta(days=30)
        lead = make_lead(step=5, last_sent_at=past)
        is_due, next_step = is_lead_due(lead)
        assert is_due is False
        assert next_step == 0


class TestHoursVsDaysPrecision:
    """Real code uses total_seconds()/3600 (hours), not .days truncation."""

    def test_step_1_just_sent_not_due(self):
        """Step 1 → step 2 requires 0 hours. Just-sent is not yet due at step 2."""
        # Step 1 was just sent (last_sent_at = now), so we're checking if step 2 is due
        # Since we advance to step 1, next check would be for step 2 = 72 hours
        just_now = datetime.now(timezone.utc)
        lead = make_lead(step=1, last_sent_at=just_now)
        is_due, next_step = is_lead_due(lead)
        # step=1 → next_step=2, delay=3 days=72h. Just sent = 0h elapsed. NOT due.
        assert is_due is False
        assert next_step == 2

    def test_step_1_past_72_hours_is_due(self):
        """Step 1 sent 73 hours ago (> 72h threshold) is due for step 2."""
        past_72h = datetime.now(timezone.utc) - timedelta(hours=73)
        lead = make_lead(step=1, last_sent_at=past_72h)
        is_due, next_step = is_lead_due(lead)
        assert is_due is True
        assert next_step == 2

    def test_step_1_71_hours_59_min_not_due(self):
        """Step 1 sent 71h59m ago is NOT yet due (must wait full 72h)."""
        just_under = datetime.now(timezone.utc) - timedelta(hours=72) + timedelta(minutes=1)
        lead = make_lead(step=1, last_sent_at=just_under)
        is_due, next_step = is_lead_due(lead)
        assert is_due is False
        assert next_step == 2

    def test_step_2_past_96_hours_is_due(self):
        """Step 2 sent 97 hours ago (> 96h threshold) is due for step 3."""
        past_96h = datetime.now(timezone.utc) - timedelta(hours=97)
        lead = make_lead(step=2, last_sent_at=past_96h)
        is_due, next_step = is_lead_due(lead)
        assert is_due is True
        assert next_step == 3

    def test_step_3_past_168_hours_is_due(self):
        """Step 3 sent 169 hours ago (> 168h threshold) is due for step 4."""
        past_168h = datetime.now(timezone.utc) - timedelta(hours=169)
        lead = make_lead(step=3, last_sent_at=past_168h)
        is_due, next_step = is_lead_due(lead)
        assert is_due is True
        assert next_step == 4


class TestTimezoneHandling:
    """last_email_sent_at ISO strings with different timezone offsets are handled correctly."""

    def test_z_suffixed_datetime_parsed_correctly(self):
        """ISO datetime string with Z suffix is parsed as UTC."""
        exactly_72h = datetime.now(timezone.utc) - timedelta(hours=72)
        z_iso = exactly_72h.isoformat().replace("+00:00", "Z")
        lead = make_lead(step=1, last_sent_at=z_iso)
        is_due, next_step = is_lead_due(lead)
        assert is_due is True
        assert next_step == 2

    def test_positive_offset_timezone_string(self):
        """ISO string with +HH:MM offset is converted to UTC for comparison."""
        utc_72h = datetime.now(timezone.utc) - timedelta(hours=72)
        # Convert to UTC+2
        import datetime as dt
        offset = dt.timezone(dt.timedelta(hours=2))
        local_dt = utc_72h.astimezone(offset)
        # Pass as ISO string (how CSV stores it)
        lead = make_lead(step=1, last_sent_at=local_dt.isoformat())
        is_due, next_step = is_lead_due(lead)
        assert is_due is True
        assert next_step == 2

    def test_negative_offset_timezone_string(self):
        """ISO string with -HH:MM offset is converted to UTC for comparison."""
        utc_72h = datetime.now(timezone.utc) - timedelta(hours=72)
        import datetime as dt
        offset = dt.timezone(dt.timedelta(hours=-5))
        local_dt = utc_72h.astimezone(offset)
        lead = make_lead(step=1, last_sent_at=local_dt.isoformat())
        is_due, next_step = is_lead_due(lead)
        assert is_due is True
        assert next_step == 2


class TestDelayValues:
    """Verify STEP_DELAYS mapping: {1:0, 2:3, 3:4, 4:7} days."""

    def test_step_1_next_step_2_0_days_delay(self):
        """Step 1 → 2: delay=0 days (immediate, but tested with 0h = not due since step=1)."""
        # When step=1, we're checking if step=2 is due. Step 2 has delay=3 days.
        # This test documents: step 1 with 0 delay for step 1 itself
        lead = make_lead(step=0, last_sent_at=None)  # step 0 → step 1
        is_due, next_step = is_lead_due(lead)
        assert is_due is True
        assert next_step == 1

    def test_step_1_to_2_requires_72_hours(self):
        """Step 1 advance to step 2 requires 3 days = 72 hours."""
        lead = make_lead(step=1, last_sent_at=datetime.now(timezone.utc) - timedelta(hours=71))
        is_due, _ = is_lead_due(lead)
        assert is_due is False  # 71h < 72h

        lead2 = make_lead(step=1, last_sent_at=datetime.now(timezone.utc) - timedelta(hours=73))
        is_due2, _ = is_lead_due(lead2)
        assert is_due2 is True  # 73h >= 72h
