"""
email_bud.cli — Syntolabs Email Ops CLI scripts.

All scripts in this package use absolute imports from email_bud.
Each module exposes a run() or main() CLI entry point.

Usage:
    python3 email_bud/cli/<script>.py [args]
    # or via email_bud launcher:
    email_bud send-drip
    email_bud reply-handler
    email_bud proposal-machine [subcommand]
    email_bud client-report-delivery --all | --client-id <id>
"""
