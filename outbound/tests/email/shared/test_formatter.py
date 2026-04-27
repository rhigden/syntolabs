import pytest
from email_bud.shared.formatter import make_pipeline_panel, make_funnel_panel


def test_make_pipeline_panel_returns_panel():
    data = {"lead": 312, "mql": 89, "sql": 34, "opp": 12, "won": 3}
    result = make_pipeline_panel(data)
    assert hasattr(result, 'title')
    assert result.title == "PIPELINE"
    assert result.border_style == "blue"


def test_make_funnel_panel_returns_panel():
    data = {"ready": 47, "sent": 281, "replied": 23, "bounced": 8}
    result = make_funnel_panel(data)
    assert hasattr(result, 'title')
    assert result.title == "EMAIL FUNNEL"
    assert result.border_style == "green"


def test_sequence_progress_bar_renders():
    from email_bud.shared.formatter import make_sequence_progress
    from io import StringIO
    steps = {1: 200, 2: 81, 3: 45, 4: 12, 5: 3}
    result = make_sequence_progress(steps)
    assert result.title == "SEQUENCE PROGRESS"
    # Render panel to string to verify content
    from rich.console import Console
    c = Console(file=StringIO(), force_terminal=True, width=120)
    c.print(result)
    rendered = c.file.getvalue()
    assert "Step 1" in rendered
    assert "200" in rendered


def test_lead_row_renders():
    from email_bud.shared.formatter import make_lead_row
    lead = {"id": 1, "name": "Sarah Chen", "company": "Apex Media",
            "fit_score": 82, "engagement_score": 95, "mql_status": "hot"}
    result = make_lead_row(lead, 1)
    assert result["num"] == 1
    assert result["name"] == "Sarah Chen"
    assert result["mql"] == "hot"
