#!/usr/bin/env python3
"""
simulate_week.py — Syntolabs Outbound 7-Day Simulation

Compresses 7 days of outbound operations into ~5 minutes.
Uses real lead data. Sends real Telegram notifications.
All email sends are DRY_RUN (logged, not delivered via Resend).

Usage:
    SIMULATION=true python3 email_bud/cli/simulate_week.py
"""

from __future__ import annotations

import csv
import json
import logging
import os
import random
import shutil
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

# Ensure we use the project venv
_VENV_PY = Path(__file__).resolve().parent.parent.parent / ".venv" / "bin" / "python3"
if _VENV_PY.exists() and sys.executable != str(_VENV_PY):
    import subprocess

    result = subprocess.run([str(_VENV_PY), __file__] + sys.argv[1:])
    raise SystemExit(result.returncode)

from dotenv import load_dotenv

load_dotenv(Path(__file__).parent.parent.parent / ".env")

_root = str(Path(__file__).parent.parent.parent)
if _root not in sys.path:
    sys.path.insert(0, _root)

from email_bud.data import get_all_leads, calculate_fit_score
from email_bud.templates import build_email, get_subject_variant

# Force simulation mode
os.environ["SIMULATION"] = "true"
os.environ["DRY_RUN"] = "true"

DATA_DIR = Path(__file__).parent.parent / "data"
SIM_DIR = DATA_DIR / "sim"
SIM_DIR.mkdir(parents=True, exist_ok=True)

log = logging.getLogger(__name__)
log.setLevel(logging.INFO)
_handler = logging.StreamHandler()
_handler.setFormatter(
    logging.Formatter("[SIM] %(asctime)s %(levelname)-8s %(message)s", datefmt="%H:%M:%S")
)
log.addHandler(_handler)

# ── Config ────────────────────────────────────────────────────────────────────

TELEGRAM_CHAT_ID = os.getenv("SIM_TELEGRAM_CHAT_ID", "6897103226")

# Telegram bot token — resolution order:
#   1. TELEGRAM_BOT_TOKEN in .env (canonical — set this)
#   2. OPENCLAW_TELEGRAM_BOT_TOKEN in .env (explicit override)
#   3. ~/.openclaw/openclaw.json (local dev fallback only — logs a warning)
BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "") or os.getenv("OPENCLAW_TELEGRAM_BOT_TOKEN", "")
if not BOT_TOKEN:
    try:
        openclaw_cfg = Path.home() / ".openclaw" / "openclaw.json"
        if openclaw_cfg.exists():
            cfg = json.loads(openclaw_cfg.read_text())
            BOT_TOKEN = cfg.get("channels", {}).get("telegram", {}).get("botToken", "")
            if BOT_TOKEN:
                log.warning(
                    "[CONFIG] TELEGRAM_BOT_TOKEN not set in .env — using ~/.openclaw/openclaw.json fallback. "
                    "Set TELEGRAM_BOT_TOKEN in .env to suppress this warning."
                )
    except Exception:
        pass
if not BOT_TOKEN:
    log.warning("[CONFIG] No Telegram bot token found — Telegram notifications will be skipped.")
CAL_BOOKING_URL = os.getenv(
    "CAL_BOOKING_URL", "https://cal.com/rhigden-sonam-sherpa/discovery-call"
)

DAILY_CAP = 20  # Warm-up week 1
SEND_DAYS = (1, 2, 3)  # Sim days: Tue, Wed, Thu (indices into sim week)
MAX_LEADS_PER_DAY = DAILY_CAP

# ── Reply Scenarios ──────────────────────────────────────────────────────────

REPLY_SCENARIOS = {
    "BOOKING_INTENT": {
        "weight": 30,
        "messages": [
            "Sure, I'd love to learn more. What times do you have?",
            "This sounds exactly like what we need. Let's chat.",
            "Can we set up a call this week?",
            "Interested. How do we get started?",
            "Yes, let's talk. Send me your calendar.",
        ],
    },
    "QUESTION": {
        "weight": 20,
        "messages": [
            "How does this actually work? Do we need to change our CRM?",
            "What's the pricing for a team our size?",
            "How long does setup take?",
            "Do you integrate with HubSpot?",
            "What kind of results are you seeing for agencies like ours?",
        ],
    },
    "NOT_INTERESTED": {
        "weight": 15,
        "messages": [
            "Thanks but we're all set on this front.",
            "Not a priority for us right now.",
            "Appreciate the reach out but not interested.",
        ],
    },
    "UNCLEAR": {
        "weight": 10,
        "messages": [
            "Interesting, tell me more.",
            "Sounds good, send me some info.",
            "Hmm, not sure I follow. What exactly do you do?",
        ],
    },
    "OUT_OF_OFFICE": {
        "weight": 5,
        "messages": [
            "Thanks for reaching out. I'm out until next Monday.",
            "I'm on vacation until the 15th. Will check in when I'm back.",
        ],
    },
    "AUTO_REPLY": {
        "weight": 5,
        "messages": [
            "This is an automated reply. I am currently out of the office.",
            "Auto-reply: I will respond to your email when I return.",
        ],
    },
    "WRONG_PERSON": {
        "weight": 5,
        "messages": [
            "I'm not the right person for this. You should talk to our ops lead.",
            "This isn't my area — reach out to our marketing director instead.",
        ],
    },
    "REFERRAL": {
        "weight": 3,
        "messages": [
            "You should talk to our ops lead Sarah — sarah@{company_domain}.com",
            "My colleague handles this. Let me connect you.",
        ],
    },
    "COMPETITOR": {
        "weight": 3,
        "messages": [
            "We already use Instantly for this.",
            "We have a system in place with Apollo already.",
        ],
    },
    "TOO_EXPENSIVE": {
        "weight": 2,
        "messages": [
            "Sounds great but it's out of our budget right now.",
            "Interested but $2,500 is more than we can do.",
        ],
    },
    "NO_TIME": {
        "weight": 1,
        "messages": [
            "Love this but we're swamped right now. Maybe next quarter?",
            "Timing is terrible — we're in the middle of a launch.",
        ],
    },
    "SEND_ME_INFO": {
        "weight": 1,
        "messages": [
            "Can you send me a deck?",
            "Send me more info and I'll review it.",
        ],
    },
}

# Build weighted list
WEIGHTED_TYPES = []
for rtype, config in REPLY_SCENARIOS.items():
    WEIGHTED_TYPES.extend([rtype] * config["weight"])


def pick_reply_type() -> str:
    return random.choice(WEIGHTED_TYPES)


def pick_message(rtype: str, company_domain: str = "") -> str:
    msg = random.choice(REPLY_SCENARIOS[rtype]["messages"])
    return msg.replace("{company_domain}", company_domain or "company")


# ── Telegram Notifications ───────────────────────────────────────────────────

_telegram_log: list[str] = []


def _esc(text: str) -> str:
    """Escape Telegram Markdown special characters in user-generated text."""
    for ch in "_*[]()~`>#+-=|{}.!":
        text = text.replace(ch, f"\\{ch}")
    return text


def send_telegram(message: str) -> None:
    """Send a Telegram message and log it. Falls back to plain text if Markdown fails."""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    entry = f"[{timestamp}] {message}"
    _telegram_log.append(entry)

    # Actually send via Telegram Bot API
    if BOT_TOKEN:
        import requests

        url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
        try:
            resp = requests.post(
                url,
                json={
                    "chat_id": TELEGRAM_CHAT_ID,
                    "text": message,
                    "parse_mode": "Markdown",
                },
                timeout=10,
            )
            if resp.status_code == 200:
                log.info(f"Telegram sent: {message[:80]}...")
            elif resp.status_code == 400:
                # Markdown parse error — retry with plain text
                resp2 = requests.post(
                    url,
                    json={
                        "chat_id": TELEGRAM_CHAT_ID,
                        "text": message,
                    },
                    timeout=10,
                )
                if resp2.status_code == 200:
                    log.info(f"Telegram sent (plain text): {message[:80]}...")
                else:
                    log.warning(f"Telegram API error {resp2.status_code}: {resp2.text[:200]}")
            else:
                log.warning(f"Telegram API error {resp.status_code}: {resp.text[:200]}")
        except Exception as e:
            log.warning(f"Telegram send failed: {e}")
    else:
        log.info(f"Telegram (no token): {message[:120]}")


def save_telegram_log() -> None:
    log_path = SIM_DIR / "sim_telegram_log.md"
    log_path.write_text(
        "# Simulation Telegram Log\n\n"
        + "\n\n".join(_telegram_log)
        + f"\n\n---\nTotal messages: {len(_telegram_log)}\n"
    )


# ── Simulation State ─────────────────────────────────────────────────────────

sim_leads: list[dict] = []
sim_events: list[dict] = []
sim_crm_tasks: list[dict] = []
sim_sent: dict[int, list[dict]] = {}  # day -> list of sent emails
sim_replies: dict[int, list[dict]] = {}  # day -> list of replies
sim_bookings: list[dict] = []


def load_sandbox() -> None:
    """Create sandbox copy of leads.csv."""
    src = DATA_DIR / "leads.csv"
    dst = SIM_DIR / "sim_leads.csv"
    shutil.copy2(str(src), str(dst))
    log.info(f"Sandbox created: {dst}")

    # Load into memory
    with open(dst, "r", newline="") as f:
        reader = csv.DictReader(f)
        sim_leads.extend(list(reader))

    # Filter to eligible leads
    eligible = []
    for lead in sim_leads:
        status = lead.get("status", "").strip().lower()
        enriched = lead.get("enriched_success", "").strip().lower()
        fit = calculate_fit_score(lead)
        if status == "new" and enriched == "true" and fit >= 30:
            lead["fit_score"] = str(fit)
            lead["email_sequence_step"] = "0"
            eligible.append(lead)

    eligible.sort(key=lambda l: int(l.get("fit_score", 0)), reverse=True)
    sim_leads.clear()
    sim_leads.extend(eligible)
    log.info(f"Eligible leads loaded: {len(sim_leads)} (sorted by fit score)")


def save_sandbox() -> None:
    """Save sandbox CSV back to disk."""
    dst = SIM_DIR / "sim_leads.csv"
    if not sim_leads:
        return
    with open(dst, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=sim_leads[0].keys())
        writer.writeheader()
        writer.writerows(sim_leads)


# ── Email Sending Simulation ─────────────────────────────────────────────────


def simulate_send_day(day_num: int, step: int = 1) -> list[dict]:
    """Simulate sending emails for a given day."""
    start_idx = sum(len(sim_sent.get(d, [])) for d in range(1, day_num))
    end_idx = min(start_idx + MAX_LEADS_PER_DAY, len(sim_leads))

    sent_today = []
    for i in range(start_idx, end_idx):
        lead = sim_leads[i]
        email = build_email(step, lead)
        if email is None:
            continue

        lead["email_sequence_step"] = str(step)
        lead["status"] = "sent"
        lead["last_email_sent_at"] = datetime.now().isoformat()

        sent_today.append(
            {
                "lead_id": lead.get("id"),
                "name": lead.get("name"),
                "company": lead.get("company"),
                "email": lead.get("email"),
                "step": step,
                "subject": email["subject"],
                "fit_score": lead.get("fit_score"),
            }
        )

    sim_sent[day_num] = sent_today
    return sent_today


# ── Reply Generation ─────────────────────────────────────────────────────────


def generate_replies(day_num: int, sent_leads: list[dict]) -> list[dict]:
    """Generate realistic reply events for sent leads."""
    replies = []
    reply_rate = 0.08  # 8% reply rate (slightly above industry avg for good copy)

    for lead in sent_leads:
        if random.random() < reply_rate:
            rtype = pick_reply_type()
            company_domain = lead["company"].lower().replace(" ", "").replace(".", "")
            message = pick_message(rtype, company_domain)

            replies.append(
                {
                    "lead_id": lead["lead_id"],
                    "name": lead["name"],
                    "company": lead["company"],
                    "email": lead["email"],
                    "type": rtype,
                    "message": message,
                    "day": day_num,
                    "hours_after_send": random.randint(1, 24),
                }
            )

    sim_replies[day_num] = replies
    return replies


# ── Reply Processing (Dispatches to Roberto's logic) ─────────────────────────


def process_reply(reply: dict) -> dict:
    """Process a single reply — classify, respond, create tasks, notify."""
    rtype = reply["type"]
    name = reply["name"]
    company = reply["company"]
    message = reply["message"]

    result = {
        "lead_id": reply["lead_id"],
        "name": name,
        "company": company,
        "type": rtype,
        "message": message,
        "action_taken": "",
        "task_created": False,
        "booking": False,
    }

    n = _esc(name)
    c = _esc(company)
    m = _esc(message)

    if rtype == "BOOKING_INTENT":
        result["action_taken"] = f"Sent Calendly link to {name}"
        result["booking"] = True
        booking_time = f"Day {reply['day'] + random.randint(1, 3)}, {random.choice(['10:00', '11:00', '14:00', '15:00'])} ET"
        sim_bookings.append(
            {
                "name": name,
                "company": company,
                "time": booking_time,
                "link": CAL_BOOKING_URL,
            }
        )
        send_telegram(
            f"📩 **Reply from {n} at {c} — BOOKING INTENT**\n\n"
            f'"{m}"\n\n'
            f"✅ Sent Calendly link. Awaiting booking."
        )
        # Simulate booking confirmation after a delay
        if random.random() < 0.6:  # 60% of booking intents actually book
            send_telegram(
                f"📅 **Meeting booked!**\n\n"
                f"{n} ({c})\n"
                f"Time: {booking_time}\n"
                f"Link: {CAL_BOOKING_URL}"
            )

        sim_crm_tasks.append(
            {
                "type": "BOOKING_INTENT",
                "priority": "urgent",
                "sla": "2hr",
                "lead_name": name,
                "company": company,
                "excerpt": message[:100],
                "status": "open",
            }
        )
        result["task_created"] = True

    elif rtype == "QUESTION":
        result["action_taken"] = f"Generated AI reply for {name}'s question"
        send_telegram(
            f"❓ **Question from {n} at {c}**\n\n"
            f'"{m}"\n\n'
            f"✅ Created CRM task (4hr SLA). AI reply sent."
        )
        sim_crm_tasks.append(
            {
                "type": "QUESTION",
                "priority": "normal",
                "sla": "4hr",
                "lead_name": name,
                "company": company,
                "excerpt": message[:100],
                "status": "open",
            }
        )
        result["task_created"] = True

    elif rtype == "NOT_INTERESTED":
        result["action_taken"] = f"Closed {name} — not interested"
        # Update lead in sandbox
        for lead in sim_leads:
            if lead.get("id") == str(reply["lead_id"]):
                lead["pipeline_stage"] = "closed_lost"
                lead["loss_reason"] = "not_interested"
                lead["status"] = "closed_lost"
                break
        send_telegram(
            f'🚫 **Not Interested — {n} at {c}**\n\n"{m}"\n\nLead closed. No more follow-ups.'
        )

    elif rtype == "OUT_OF_OFFICE":
        result["action_taken"] = f"OOO noted for {name}, follow-up scheduled"
        send_telegram(f'🏖️ **OOO — {n} at {c}**\n\n"{m}"\n\nFollow-up scheduled for return date.')

    elif rtype == "AUTO_REPLY":
        result["action_taken"] = f"Auto-reply from {name} — skipped"

    elif rtype == "WRONG_PERSON":
        result["action_taken"] = f"Asked {name} for correct contact"
        send_telegram(
            f"🔄 **Wrong Person — {n} at {c}**\n\n"
            f'"{m}"\n\n'
            f"Asked for correct contact. FOLLOW_UP task created."
        )
        sim_crm_tasks.append(
            {
                "type": "WRONG_PERSON",
                "priority": "normal",
                "sla": "4hr",
                "lead_name": name,
                "company": company,
                "excerpt": message[:100],
                "status": "open",
            }
        )
        result["task_created"] = True

    elif rtype == "REFERRAL":
        result["action_taken"] = f"Thanked {name}, asked for colleague email"
        send_telegram(
            f"🤝 **Referral from {n} at {c}**\n\n"
            f'"{m}"\n\n'
            f"Thanked them. Asked for colleague's email."
        )

    elif rtype == "COMPETITOR":
        result["action_taken"] = f"Competitor objection handled for {name}"
        send_telegram(
            f"⚔️ **Competitor — {n} at {c}**\n\n"
            f'"{m}"\n\n'
            f"Handled: differentiated as done-for-you service, not a tool."
        )

    elif rtype == "TOO_EXPENSIVE":
        result["action_taken"] = f"Budget objection handled for {name}"
        send_telegram(
            f"💰 **Budget Objection — {n} at {c}**\n\n"
            f'"{m}"\n\n'
            f"Handled: focused on ROI (15+ hrs/month saved)."
        )

    elif rtype == "NO_TIME":
        result["action_taken"] = f"Timing objection noted for {name}"
        send_telegram(
            f'⏰ **No Time — {n} at {c}**\n\n"{m}"\n\nAsked for better timing. Will follow up.'
        )

    elif rtype == "SEND_ME_INFO":
        result["action_taken"] = f"Sent info + Calendly to {name}"
        send_telegram(
            f"📋 **Send Me Info — {n} at {c}**\n\n"
            f'"{m}"\n\n'
            f"Sent brief offer summary + Calendly link."
        )

    elif rtype == "UNCLEAR":
        result["action_taken"] = f"Sent warm check-in to {name}"
        send_telegram(
            f"🤔 **Unclear Reply — {n} at {c}**\n\n"
            f'"{m}"\n\n'
            f"Sent warm check-in. CRM task created for review."
        )
        sim_crm_tasks.append(
            {
                "type": "UNCLEAR",
                "priority": "normal",
                "sla": "4hr",
                "lead_name": name,
                "company": company,
                "excerpt": message[:100],
                "status": "open",
            }
        )
        result["task_created"] = True

    elif rtype == "POSITIVE_ACK":
        result["action_taken"] = f"Acknowledged {name}'s reply"

    return result


# ── Daily Report ──────────────────────────────────────────────────────────────


def generate_daily_report(day_num: int, sent: list, replies: list, processed: list) -> str:
    day_names = {1: "Tuesday", 2: "Wednesday", 3: "Thursday"}
    day_name = day_names.get(day_num, f"Day {day_num}")

    bookings = [p for p in processed if p.get("booking")]
    tasks = [p for p in processed if p.get("task_created")]

    report = (
        f"📊 **Daily Report — {day_name} (Day {day_num})**\n\n"
        f"Sent: {len(sent)}\n"
        f"Replies: {len(replies)}\n"
        f"Bookings: {len(bookings)}\n"
        f"Tasks: {len(tasks)}\n"
        f"Reply rate: {len(replies) / max(len(sent), 1) * 100:.1f}%"
    )
    return report


# ── Weekly Report ─────────────────────────────────────────────────────────────


def generate_weekly_report() -> str:
    total_sent = sum(len(s) for s in sim_sent.values())
    total_replies = sum(len(r) for r in sim_replies.values())
    reply_rate = total_replies / max(total_sent, 1) * 100

    # Count by type
    type_counts: dict[str, int] = {}
    for replies in sim_replies.values():
        for r in replies:
            t = r["type"]
            type_counts[t] = type_counts.get(t, 0) + 1

    # Subject line performance
    subject_replies: dict[str, int] = {}
    subject_sends: dict[str, int] = {}
    for day, sent in sim_sent.items():
        for s in sent:
            subj = s["subject"]
            subject_sends[subj] = subject_sends.get(subj, 0) + 1
    for day, replies in sim_replies.items():
        for r in replies:
            # Find the subject for this lead
            for d, sent in sim_sent.items():
                for s in sent:
                    if s["lead_id"] == r["lead_id"]:
                        subj = s["subject"]
                        subject_replies[subj] = subject_replies.get(subj, 0) + 1

    best_subject = max(subject_replies.items(), key=lambda x: x[1])[0] if subject_replies else "N/A"

    report = f"""📈 **Weekly Report — 7-Day Simulation Summary**

📧 Emails sent: {total_sent}
📩 Replies received: {total_replies} ({reply_rate:.1f}% reply rate)
📅 Meetings booked: {len(sim_bookings)}
📋 CRM tasks created: {len(sim_crm_tasks)}

**Reply Breakdown:**
"""
    for t, count in sorted(type_counts.items(), key=lambda x: x[1], reverse=True):
        report += f"  • {t}: {count}\n"

    report += f"\n**Best Subject Line:** {best_subject}\n"
    report += f"\n**Warm-up Cap:** {DAILY_CAP}/day (Week 1-2)\n"
    report += f"\n**Top Leads by Fit Score:**\n"
    for lead in sim_leads[:5]:
        report += f"  • {lead.get('name')} ({lead.get('company')}) — fit: {lead.get('fit_score')}\n"

    return report


# ── Main Simulation Loop ─────────────────────────────────────────────────────


def run() -> None:
    start_time = time.time()

    send_telegram(
        "🤖 **Roberto — 7-Day Simulation Starting**\n\n"
        f"Leads: 906\n"
        f"Warm-up cap: {DAILY_CAP}/day\n"
        f"Duration: ~5 minutes\n"
        f"Mode: DRY_RUN (emails logged, not sent)\n\n"
        "Let's go."
    )

    # 1. Create sandbox
    log.info("Creating sandbox...")
    load_sandbox()

    # 2. Simulate 7 days
    day_schedule = {
        1: {"action": "send", "step": 1, "name": "Tuesday"},
        2: {"action": "send", "step": 1, "name": "Wednesday"},
        3: {"action": "send", "step": 1, "name": "Thursday"},
        4: {"action": "skip", "name": "Friday (no send day)"},
        5: {"action": "skip", "name": "Monday (no send day)"},
        6: {"action": "send", "step": 2, "name": "Tuesday (Step 2)"},
        7: {"action": "send", "step": 2, "name": "Wednesday (Step 2)"},
    }

    all_processed: list[dict] = []

    for day_num in range(1, 8):
        schedule = day_schedule[day_num]
        day_start = time.time()

        send_telegram(f"📅 **Day {day_num} — {schedule['name']}**")

        if schedule["action"] == "send":
            step = schedule["step"]
            log.info(f"Day {day_num}: Sending {MAX_LEADS_PER_DAY} Step {step} emails...")

            sent = simulate_send_day(day_num, step)
            log.info(f"  Sent: {len(sent)} emails")

            # Generate replies
            replies = generate_replies(day_num, sent)
            log.info(f"  Generated: {len(replies)} replies")

            # Process each reply
            processed = []
            for reply in replies:
                result = process_reply(reply)
                processed.append(result)
                all_processed.append(result)
                time.sleep(0.3)  # Small delay for realism

            # Daily report
            report = generate_daily_report(day_num, sent, replies, processed)
            time.sleep(0.5)
            send_telegram(report)

        else:
            log.info(f"Day {day_num}: {schedule['name']} — no sends")
            # Process any delayed replies from previous days
            time.sleep(0.3)

        # Simulate time passing
        elapsed = time.time() - day_start
        remaining = max(0.5, 3.0 - elapsed)  # ~3 seconds per simulated day
        time.sleep(remaining)

    # 3. Save sandbox
    save_sandbox()

    # 4. Save CRM tasks
    tasks_path = SIM_DIR / "sim_crm_tasks.json"
    tasks_path.write_text(json.dumps(sim_crm_tasks, indent=2))

    # 5. Save events
    events = []
    for day, sent in sim_sent.items():
        for s in sent:
            events.append({"day": day, "type": "send", **s})
    for day, replies in sim_replies.items():
        for r in replies:
            events.append({"day": day, "type": "reply", **r})
    events_path = SIM_DIR / "sim_events.json"
    events_path.write_text(json.dumps(events, indent=2))

    # 6. Generate weekly report
    weekly = generate_weekly_report()
    report_path = SIM_DIR / "sim_report.md"
    report_path.write_text(weekly)

    # 7. Save Telegram log
    save_telegram_log()

    # 8. Send weekly report to Telegram
    time.sleep(0.5)
    send_telegram(weekly)

    # 9. Final status
    elapsed = time.time() - start_time
    send_telegram(
        f"✅ **Simulation Complete**\n\n"
        f"Duration: {elapsed:.1f}s\n"
        f"Total sent: {sum(len(s) for s in sim_sent.values())}\n"
        f"Total replies: {sum(len(r) for r in sim_replies.values())}\n"
        f"Bookings: {len(sim_bookings)}\n"
        f"Tasks: {len(sim_crm_tasks)}\n\n"
        f"Full report: `email_bud/data/sim/sim_report.md`"
    )

    log.info(f"Simulation complete in {elapsed:.1f}s")
    log.info(f"Reports saved to {SIM_DIR}")


if __name__ == "__main__":
    run()
