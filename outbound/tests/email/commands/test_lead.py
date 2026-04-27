from email_bud.commands.lead import find_lead


def test_find_lead_returns_none_for_nonexistent():
    result = find_lead(999999)
    assert result is None


def test_find_lead_with_mock():
    import unittest.mock as mock
    with mock.patch("email_bud.commands.lead.get_all_leads", return_value=[
        {"id": 42, "name": "Test User", "email": "test@example.com",
         "company": "Acme", "status": "sent", "email_sequence_step": 2,
         "fit_score": 75, "engagement_score": 50, "mql_status": "warm",
         "pipeline_stage": "MQL", "enriched_success": "true"}
    ]):
        result = find_lead(42)
        assert result is not None
        assert result["name"] == "Test User"
