#!/bin/bash
# Setup WSL2 cron for outbound engine (5 jobs only)
# Run inside WSL2: bash tasks/setup-wsl-cron.sh

PROJECT_ROOT="/mnt/c/Users/user/Desktop/SecondBrain/projects/syntolabs/outbound"
LOG_DIR="$PROJECT_ROOT/email_bud/data/logs"

cd "$PROJECT_ROOT" || exit 1

# Ensure uv is available
export PATH="$HOME/.local/bin:$PATH"
which uv >/dev/null || { echo "uv not found. Install first."; exit 1; }

# Create crontab
cat > /tmp/syntolabs-cron <<EOF
# Synto Labs — Outbound Engine (WSL2)
SHELL=/bin/bash
PATH=/usr/local/bin:/usr/bin:/bin:$HOME/.local/bin
PROJECT_ROOT=$PROJECT_ROOT

# 1. Send drip — Tue-Thu 9am + 11am ET (13:00 + 15:00 UTC)
0 13,15 * * 2,3,4 cd \$PROJECT_ROOT && uv run email_bud/cli/send_drip.py >> \$PROJECT_ROOT/email_bud/data/logs/send_drip.log 2>&1

# 2. Reply handler — every 10 min
*/10 * * * * cd \$PROJECT_ROOT && uv run email_bud/cli/reply_handler.py >> \$PROJECT_ROOT/email_bud/data/logs/reply_handler.log 2>&1

# 3. Webhook server keepalive — every 5 min
*/5 * * * * pgrep -f "start_webhook.py" > /dev/null || cd \$PROJECT_ROOT && uv run email_bud/cli/start_webhook.py >> \$PROJECT_ROOT/email_bud/data/logs/webhook_server.log 2>&1 &

# 4. System monitor — every 30 min
*/30 * * * * cd \$PROJECT_ROOT && uv run email_bud/cli/system_monitor.py >> \$PROJECT_ROOT/email_bud/data/logs/system_monitor.log 2>&1

# 5. Backup — daily midnight ET (04:00 UTC)
0 4 * * * cd \$PROJECT_ROOT && uv run email_bud/cli/backup_data.py >> \$PROJECT_ROOT/email_bud/data/logs/backup.log 2>&1
EOF

# Install crontab
crontab /tmp/syntolabs-cron
rm /tmp/syntolabs-cron

# Start cron service
sudo service cron start 2>/dev/null || sudo systemctl start cron 2>/dev/null || echo "Start cron manually: sudo service cron start"

echo "Crontab installed. Verify:"
crontab -l
