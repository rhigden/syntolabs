#!/bin/bash
# orchestrate.sh — One-shot task runner for all subagents
# Usage: ./orchestrate.sh <agent> <task>
# Example: ./orchestrate.sh roberto preflight

set -e

ROOT="/mnt/c/Users/user/Desktop/SecondBrain"
export PATH="$HOME/.local/bin:$PATH"

agent="${1:-}"
task="${2:-}"

[[ -z "$agent" ]] && { echo "Usage: $0 <agent> <task>"; exit 1; }

case "$agent" in
  roberto|outbound)
    WS="$ROOT/projects/syntolabs/outbound"
    ;;
  bret|growth)
    WS="$ROOT/projects/syntolabs/growth"
    ;;
  fletcher|landingpage)
    WS="$ROOT/projects/syntolabs/landingpage"
    ;;
  revops|operations)
    WS="$ROOT/projects/syntolabs/operations"
    ;;
  bart|ceo)
    WS="$ROOT/projects/syntolabs/.workspace"
    ;;
  *)
    echo "Unknown agent: $agent"
    echo "Valid: roberto, bret, fletcher, revops, bart"
    exit 1
    ;;
esac

echo "→ [$agent] $task"
cd "$WS"

# Map common tasks to commands
case "$task" in
  preflight)
    uv run email_bud/cli/preflight.py
    ;;
  send)
    uv run email_bud/cli/send_drip.py
    ;;
  reply)
    uv run email_bud/cli/reply_handler.py
    ;;
  webhook)
    uv run email_bud/cli/start_webhook.py
    ;;
  monitor)
    uv run email_bud/cli/system_monitor.py
    ;;
  backup)
    uv run email_bud/cli/backup_data.py
    ;;
  stale)
    uv run email_bud/cli/stale_check.py
    ;;
  *)
    # Pass through as raw command
    uv run "$task"
    ;;
esac
