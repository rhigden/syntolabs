"""Pydantic models for Lead data."""
from typing import Any

from pydantic import BaseModel, ValidationError, model_validator


class Lead(BaseModel):
    """Validated Lead model — used at CSV load time and for API boundaries."""

    id: int = 0  # default 0 — parse_before intercepts missing/invalid before coercion
    name: str = ""
    company: str = ""
    email: str = ""
    status: str = "new"
    email_sequence_step: int = 0
    fit_score: int = 0
    engagement_score: int = 0
    total_score: int = 0

    @model_validator(mode="before")
    @classmethod
    def parse_before(cls, data: dict[str, Any]) -> dict[str, Any]:
        """Intercept raw dict before field-level validation. Raise on missing/invalid id."""
        if isinstance(data, dict):
            id_val = data.get("id")
            if id_val is None or id_val == "":
                raise ValueError("Lead id is required")
            if isinstance(id_val, str):
                try:
                    int(id_val)
                except ValueError:
                    raise ValueError(f"Lead id must be a valid integer, got: {id_val!r}")
        return data



def parse_lead(row: dict[str, Any]) -> Lead | None:
    """Parse a CSV row dict into a Lead model.

    Returns None if the row is malformed (missing/invalid id) instead of crashing.
    This preserves the existing _load_csv() -> list[dict] return type so callers
    like get_all_leads(), get_lead_by_id(), etc. are not broken.
    """
    try:
        return Lead(**row)
    except ValidationError:
        return None