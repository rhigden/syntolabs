---
title: Resend Setup
date: 2026-04-02
tags:
  - resend
  - email
  - webhook
  - syntolabs
aliases:
  - Resend Email Setup
  - Resend Configuration
---

# Resend Setup

Scripts for managing Resend email sending and receiving.

## Prerequisites

```bash
bun install
```

## Scripts

### Create Webhook

Creates a webhook to receive `email.received` events:

```bash
bun run setup/create-webhook.ts
```

### List Webhooks

Lists all webhooks configured in Resend:

```bash
bun run setup/list-webhooks.ts
```

## Email Configuration

### Sending

- **From address**: `team@syntolabs.xyz`
- **API**: Uses Resend API directly

### Receiving

> [!abstract] Email Receiving Architecture
> To receive emails at `team@syntolabs.xyz`:

1. **MX records** (configured):

| Type | Host | Priority | Value |
| ---- | ---- | -------- | ----- |
| MX | @ | 10 | `inbound-smtp.us-east-1.amazonaws.com` |

2. **Webhook** is configured to receive `email.received` events
3. **Endpoint**: `https://syntolabs.xyz/api/webhooks/resend`

## Environment Variables

Required in `.env.local`:

- `RESEND_API_KEY` - Your Resend API key
- `RESEND_WEBHOOK_SECRET` - Webhook signing secret

## Testing

Send an email to `team@syntolabs.xyz` from an external account to test receiving. The webhook at `/api/webhooks/resend` will trigger.
