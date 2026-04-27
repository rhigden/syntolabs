import os
from typing import Any, Callable

# ---------------------------------------------------------------------------
# Primary data-driven structure for email sequence
# ---------------------------------------------------------------------------
# Adding a new step only requires:
#   1. A new entry in EMAIL_STEPS
#   2. A new _stepN_email() function
# No changes to build_email's dispatch logic needed.
# ---------------------------------------------------------------------------

EMAIL_STEPS: list[dict[str, Any]] = [
    {
        "step": 1,
        "subjects": [
            "drowning in leads?",
            "lead response question",
        ],
        "delay": 0,
        "body_fn": "_step1_email",
    },
    {
        "step": 2,
        "subjects": [
            "first responder wins",
            "response time question",
        ],
        "delay": 3,
        "body_fn": "_step2_email",
    },
    {
        "step": 3,
        "subjects": [
            "47-second response time",
            "your lead response time",
        ],
        "delay": 4,
        "body_fn": "_step3_email",
    },
    {
        "step": 4,
        "subjects": [
            "closing the loop",
            "last note",
        ],
        "delay": 7,
        "body_fn": "_step4_email",
    },
]

# Backward-compatible aliases — derived from EMAIL_STEPS
SUBJECT_VARIANTS: dict[int, list[str]] = {s["step"]: s["subjects"] for s in EMAIL_STEPS}
STEP_DELAYS: dict[int, int] = {s["step"]: s["delay"] for s in EMAIL_STEPS}

UNSUBSCRIBE_INSTRUCTION = "reply 'unsubscribe' to stop"
FOOTER = f"Synto Labs · Toronto, ON · {UNSUBSCRIBE_INSTRUCTION}"
CAL_BOOKING_URL = os.getenv(
    "CAL_BOOKING_URL", "https://cal.com/rhigden-sonam-sherpa/discovery-call"
)


def get_subject_variant(
    step: int,
    lead_id: int,
    company: str = "",
    first_name: str = "",
) -> str:
    """Get deterministic subject variant based on lead_id.

    Args:
        step: Sequence step (1-4).
        lead_id: Integer lead ID used for modulo selection.
        company: Company name for subject personalization.
        first_name: First name for subject personalization.

    Returns:
        Subject line string for the given step, or "following up" if step not found.
    """
    for s in EMAIL_STEPS:
        if s["step"] == step:
            variants: list[str] = s["subjects"]
            subject = variants[lead_id % len(variants)]
            return subject.format(company=company or "your company", first_name=first_name or "")
    return "following up"


def build_email(step: int, lead: dict[str, Any]) -> dict[str, Any] | None:
    """Build email content for a given step and lead.

    Args:
        step: Sequence step (1-4)
        lead: Lead dict with name, company, personalization_angle

    Returns:
        dict with 'subject' and 'body' keys, or None if lead is malformed
    """
    from email_bud.lead_models import parse_lead

    lead_model = parse_lead(lead)
    if lead_model is None:
        return None
    lead_id = lead_model.id

    name = lead.get("name", "")
    company = lead.get("company", "")
    personalization_angle = lead.get("personalized", "")
    # Inline format_personalization logic
    if (
        personalization_angle
        and len(personalization_angle) < 200
        and "\n" not in personalization_angle
    ):
        hook = personalization_angle.strip()
    else:
        hook = ""

    # Enrichment data (sanitize for email injection)
    enriched_services = lead.get("enriched_services") or ""
    enriched_description = lead.get("enriched_description") or ""
    if enriched_services:
        enriched_services = enriched_services.replace("\r\n", " ").replace("\n", " ")[:100]
    if enriched_description:
        enriched_description = enriched_description.replace("\r\n", " ").replace("\n", " ")[:100]

    first = name.split()[0] if name else ""
    subject = get_subject_variant(step, lead_id, company=company, first_name=first)

    # Compute day-of-week for Step 2 personalization
    last_sent = lead.get("last_email_sent_at", "")
    day_sent = ""
    if last_sent and last_sent not in ("", "None"):
        try:
            from datetime import datetime

            dt = datetime.fromisoformat(last_sent.replace("Z", "+00:00"))
            day_sent = dt.strftime("%A")
        except (ValueError, TypeError):
            pass

    # Dispatch table — each entry adapts the step function to the available args.
    # Adding a new step only requires a new lambda here; build_email itself
    # does not need to be modified.
    _BODY_DISPATCH: dict[int, Callable[[], str]] = {
        1: lambda: _step1_email(
            name,
            company,
            hook,
            enriched_services=enriched_services or None,
            enriched_description=enriched_description or None,
        ),
        2: lambda: _step2_email(name, company, day_sent=day_sent),
        3: lambda: _step3_email(name, company),
        4: lambda: _step4_email(name, company, specific_wish=""),
    }

    # Guard: step must be in the dispatch table. Calling with unknown step
    # (e.g. step 5 from a legacy lead) would raise KeyError. Return None instead
    # so callers can fall back gracefully.
    if step not in _BODY_DISPATCH:
        return None

    body = _BODY_DISPATCH[step]()

    return {"subject": subject, "body": body, "html_body": _wrap_html(body, lead_id=str(lead_id), email=lead.get("email", ""))}


def _step1_email(
    name: str,
    company: str,
    hook: str = "",
    enriched_services: str | None = None,
    enriched_description: str | None = None,
) -> str:
    """Generate Step 1 cold email body — The Trigger Hook (Day 0).

    Arc: Their pain → response speed problem → soft ask.

    Args:
        name: Lead's full name.
        company: Company name.
        hook: Optional personalization hook from lead data.
        enriched_services: Optional enriched services string (pre-sanitized).
        enriched_description: Optional enriched description string (pre-sanitized).

    Returns:
        Plain-text email body for Step 1.
    """
    first = name.split()[0] if name else None
    greeting = f"Hi {first}," if first else "Hi,"
    co = company or "your company"

    return f"""{greeting}

Most agencies I talk to are drowning in leads — the problem is the ones that slip through the cracks because they respond too slowly.

Generating inbound is hard. Closing it is a different game. The agencies that grow fastest aren't always the best at their craft — they're just faster at responding.

The AI Lead Response Engine responds to every inbound lead in 47 seconds, around the clock, without human forgetfulness getting in the way.

Is that a gap you're working to close?

\u2014 Rhigden
{FOOTER}
"""


def _step2_email(name: str, company: str, day_sent: str = "") -> str:
    """Generate Step 2 cold email body — Industry Data Reframe (Day 3).

    Arc: First-responder angle → 78% stat → soft CTA.

    Args:
        name: Lead's full name.
        company: Company name.
        day_sent: Day of week Email 1 was sent (e.g. "Tuesday").

    Returns:
        Plain-text email body for Step 2.
    """
    first = name.split()[0] if name else None
    co = company or "your company"
    day_line = f" on {day_sent}" if day_sent else ""

    return f"""{first} \u2014 different angle on what I mentioned{day_line}:

78% of buyers go with the first company that contacts them.

Not the best pitch. Not the cheapest price. The first response.

Most agencies I talk to are spending real money on lead gen. Then losing the leads they already paid for because they respond too slowly — or forget to follow up entirely.

Human forgetfulness. That's the enemy.

If that's not a gap you're actively solving, worth a quick look.

\u2014 Rhigden
{FOOTER}
"""


def _step3_email(name: str, company: str) -> str:
    """Generate Step 3 cold email body — Free Lead Response Diagnostic (Day 7).

    Arc: Free diagnostic offer → 47-second guarantee → pricing anchor → Calendly.

    Args:
        name: Lead's full name.
        company: Company name.

    Returns:
        Plain-text email body for Step 3.
    """
    first = name.split()[0] if name else None
    co = company or "your company"

    return f"""{first} \u2014 quick offer: we do a Lead Response Diagnostic. 20 minutes, no charge, no pitch.

We look at where leads are slipping through for {co}, how fast they're being touched, and where the drop-off is. You walk away with a clear picture of what's leaking \u2014 whether you work with us or not.

The fix is the AI Lead Response Engine: every inbound lead gets a response in 47 seconds, or you get your money back. No human forgetfulness. No leads going cold.

If you want to close that gap, we also run a 30-day pilot for $997 \u2014 credited toward the $1,997/month plan if you convert.

Two slots open next week:
{CAL_BOOKING_URL}

\u2014 Rhigden
{FOOTER}
"""


def _step4_email(name: str, company: str, specific_wish: str = "") -> str:
    """Generate Step 4 cold email body — Breakup (Day 14).

    Arc: Clean close. No ask. Door stays open.

    Args:
        name: Lead's full name.
        company: Company name.
        specific_wish: Optional specific thing to wish luck on (e.g. "your Q2 launch").

    Returns:
        Plain-text email body for Step 4.
    """
    first = name.split()[0] if name else None
    co = company or "your company"
    wish_line = specific_wish if specific_wish else co

    return f"""{first} \u2014 sending one last note, don't want to keep filling your inbox.

If timing is off or this isn't relevant right now, completely understand. If lead response ever becomes a priority \u2014 whether that's now or when you're ready to stop losing leads to slow follow-up \u2014 the offer stands.

You don't need to hire an SDR to fix this. The AI Lead Response Engine handles it for $1,997/month.

Either way, good luck with {wish_line}.

\u2014 Rhigden
{FOOTER}
"""


def get_idempotency_key(lead_id: int, step: int) -> str:
    """Generate idempotency key for a lead/step combo.

    Args:
        lead_id: Integer lead ID.
        step: Sequence step (1-5).

    Returns:
        Idempotency key in format 'step-{step}/lead-{lead_id}'.
    """
    return f"step-{step}/lead-{lead_id}"


def _wrap_html(text: str, lead_id: str = "", email: str = "") -> str:
    """Wrap plain-text email body in minimal HTML with a tracking pixel.

    Args:
        text: Plain-text email body.
        lead_id: Lead ID for open tracking pixel URL.
        email: Lead email for open tracking pixel URL (fallback if lead_id missing).

    Returns:
        HTML string with the email body wrapped and a 1x1 tracking pixel appended.
    """
    escaped = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    funnel_url = os.getenv("TAILSCALE_FUNNEL_URL", "https://sonams-laptop-2.tail3d276f.ts.net").rstrip("/")
    if lead_id:
        pixel_url = f"{funnel_url}/track/open/{lead_id}"
    elif email:
        import urllib.parse
        encoded = urllib.parse.quote(email)
        pixel_url = f"{funnel_url}/track/open?e={encoded}"
    else:
        pixel_url = f"{funnel_url}/track/open"
    return f'<html><body><pre style="white-space:pre-wrap;word-break:break-word;">{escaped}</pre><img src="{pixel_url}" width="1" height="1" alt="" style="display:none" /></body></html>'
