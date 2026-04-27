#!/bin/bash
# spawn.sh — Spawn a Pi subagent in the target workspace
# Usage: ./spawn.sh <agent-name>
# Agents: bart|ceo, roberto|sdr|cso, bret|cmo, fletcher|cto, revops

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"

agent="${1:-}"
[[ -z "$agent" ]] && { echo "Usage: $0 <agent-name>"; echo "Agents: bart, roberto, bret, fletcher, revops"; exit 1; }

case "$agent" in
  bart|ceo)
    TARGET="$PROJECT_ROOT/.workspace"
    ;;
  roberto|sdr|cso|rsdr)
    TARGET="$PROJECT_ROOT/outbound/.workspace"
    ;;
  bret|cmo)
    TARGET="$PROJECT_ROOT/growth/.workspace"
    ;;
  fletcher|cto)
    TARGET="$PROJECT_ROOT/landingpage"
    ;;
  revops)
    TARGET="$PROJECT_ROOT/operations/.workspace"
    ;;
  *)
    echo "Unknown agent: $agent"
    echo "Valid: bart, roberto, bret, fletcher, revops"
    exit 1
    ;;
esac

echo "→ Spawning Pi for '$agent' in: $TARGET"
cd "$TARGET" && pi
