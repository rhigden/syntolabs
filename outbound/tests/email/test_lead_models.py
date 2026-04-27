# tests/email/test_lead_models.py
import pytest
from email_bud.lead_models import Lead, parse_lead
from pydantic import ValidationError

def test_valid_lead_parses():
    """A valid lead dict parses into a Lead model."""
    data = {
        "id": "42", "name": "Alice", "company": "Acme",
        "email": "alice@acme.com", "status": "new",
        "email_sequence_step": "0", "fit_score": "50",
    }
    lead = Lead(**data)
    assert lead.id == 42
    assert lead.email == "alice@acme.com"

def test_non_numeric_id_raises():
    """A lead with non-numeric id raises ValidationError."""
    data = {"id": "bad", "email": "a@b.com", "status": "new"}
    with pytest.raises(ValidationError):
        Lead(**data)

def test_parse_lead_returns_none_for_malformed():
    """parse_lead() returns None for malformed rows instead of crashing."""
    data = {"id": "bad", "email": "a@b.com", "status": "new"}
    result = parse_lead(data)
    assert result is None