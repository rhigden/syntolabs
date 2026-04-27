# Rules — Critical System Rules

These rules apply to ALL agents working in this workspace.

## Outbound Engine Rules

1. **`DRY_RUN` defaults to `True`** — never change this programmatically. Every script checks it and logs accordingly.

2. **Never mark a lead as sent before Resend confirms success** — wait for the API response.

3. **Verify all webhook payloads with `RESEND_WEBHOOK_SECRET`** — never trust unsigned payloads.

4. **Never commit `.env` files or secrets** — they don't belong in git.

5. **Every outbound script:** venv enforcement + `load_dotenv()` + `is_dry_run()` check + file logging.

## Locking

`_save_csv()` in `email_bud/data.py` does NOT acquire `.leads.lock`. Callers (`update_lead()`, `increment_lead_field()`) must hold the lock. Always use non-blocking `fcntl.LOCK_EX | fcntl.LOCK_NB` with a 10s timeout loop.

On macOS: `lsof path/.leads.lock` / `fuser path/.leads.lock` find orphaned holders. `rm -f path/.leads.lock` clears them.

## Venv Enforcement

Do NOT `source .venv/bin/activate`. Scripts check `sys.executable` and re-run via the correct interpreter automatically. Always run scripts as `python3 email_bud/cli/<script>.py` from the `outbound/` directory.

## OpenClaw Integration

- **OpenClaw binary:** `/opt/homebrew/bin/openclaw`
- **Skill sync:** After adding skills to `outbound/.agent/skills/`, run `python3 outbound/email_bud/cli/sync_workspace_skills.py`
- **rsdr skill** lives at `.agent/skills/rsdr/` (NOT in the public `syntolabs-sdr-engine` repo)

## Entry Gate for Cold Emails

`enriched_success = "true"` AND `fit_score >= 30` AND `pipeline_stage IN ("lead", "mql", "sql")` required before Step 1. Empty `pipeline_stage` passes.

## Due-Lead Check

`is_lead_due()` uses UTC + hours (not local time or days truncation). Hours elapsed = `(now_utc - last_sent).total_seconds() / 3600`.

## MQL Write

`send_drip.py` writes `pipeline_stage="MQL"` on successful first send.

## Tracking Pixel

Dual tracking via Resend webhook (`handle_opened`) and tracking pixel endpoints (`/track/open/<lead_id>`, `/track/open?e=`). Both call `increment_lead_field` directly.

## System Monitor

`python3 email_bud/cli/system_monitor.py` — cron health check. Verifies webhook (localhost + Tailscale Funnel), Resend domain (open/click tracking), daily sends cap, reply handler activity. Sends Telegram alerts via `openclaw system event`.
