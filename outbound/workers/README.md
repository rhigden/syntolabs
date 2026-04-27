# Cloudflare Webhook Worker

Replaces local Flask webhook server. No laptop required.

## What It Does

| Route | Method | Purpose |
|-------|--------|---------|
| `/webhook` | POST | Receives Resend webhooks (open, click, bounce, deliver) |
| `/events` | GET | Python scripts fetch recent events |
| `/track/open/<id>` | GET | Tracking pixel (1x1 gif) |
| `/health` | GET | Health check |

## Setup

```bash
cd workers

# 1. Login to Cloudflare
wrangler login

# 2. Create KV namespace (once)
wrangler kv:namespace create "WEBHOOK_KV"
# Copy the ID into wrangler.toml

# 3. Deploy
wrangler deploy

# 4. Get the worker URL (e.g., https://syntolabs-webhooks.your-account.workers.dev)
# Add it to ../.env:
#   WEBHOOK_WORKER_URL=https://syntolabs-webhooks.your-account.workers.dev
```

## Resend Webhook Config

In Resend dashboard, set webhook URL to:
```
https://syntolabs-webhooks.your-account.workers.dev/webhook
```

## How Python Scripts Use It

```python
from email_bud.webhook_client import get_recent_events, get_opens

# Get events from last hour
events = get_recent_events(since_hours=1)

# Get opened emails
opened = get_opens(since_hours=24)
```

## Architecture

```
Resend → Cloudflare Worker → KV (30-day TTL)
                              ↓
Python scripts ← /events endpoint
```

No local server. No Tailscale. No laptop running.
