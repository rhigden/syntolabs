def test_lead_status_is_string_enum():
    from email_bud.status import LeadStatus
    assert LeadStatus.NEW == "new"
    assert isinstance(LeadStatus.NEW, str)
