#!/bin/bash
# Deploy webhook worker to Cloudflare
# Prerequisites: wrangler installed, logged in (`wrangler login`)

cd "$(dirname "$0")"

echo "→ Deploying webhook worker..."

# Check if logged in
if ! wrangler whoami >/dev/null 2>&1; then
    echo "Not logged in. Run: wrangler login"
    exit 1
fi

# Create KV namespace if needed (first time only)
echo "→ Checking KV namespace..."
wrangler kv:namespace list | grep -q "WEBHOOK_KV" || {
    echo "Creating KV namespace..."
    wrangler kv:namespace create "WEBHOOK_KV"
    echo "Update wrangler.toml with the namespace ID above"
    exit 0
}

# Deploy
wrangler deploy

echo "→ Done. Update .env WEBHOOK_WORKER_URL with the deployed URL."
