"""Status constants for lead lifecycle — eliminates scattered string literals."""

from enum import StrEnum


class LeadStatus(StrEnum):
    """Valid values for the status field in leads.csv."""

    NEW = "new"
    SENT = "sent"
    BOUNCED = "bounced"
    COMPLAINED = "complained"
    REPLIED = "replied"
    CUSTOMER = "customer"
    CLOSED_LOST = "closed_lost"
    SUPPRESSED = "suppressed"


class MQLStatus(StrEnum):
    """MQL segmentation tiers."""

    HOT = "hot"
    WARM = "warm"
    COOL = "cool"
    COLD = "cold"


class PipelineStage(StrEnum):
    """Pipeline stages."""

    LEAD = "lead"
    MQL = "mql"
    SQL = "sql"
    OPPORTUNITY = "opportunity"
    PROPOSAL = "proposal"
    COLD_LEAD = "cold_lead"
    CLOSED_WON = "closed_won"
    CLOSED_LOST = "closed_lost"
