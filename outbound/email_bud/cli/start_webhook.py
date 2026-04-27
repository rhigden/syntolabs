#!/usr/bin/env python3
"""
start_webhook.py — Launch the Syntolabs webhook server.

Must run on port 5000 for Resend + Calendly webhooks to reach it.

TUNNEL: Tailscale Funnel (preferred over ngrok)
    # First, ensure tailscaled is running and authenticated
    tailscale --socket=/var/run/tailscaled.sock up

    # Enable Funnel to expose localhost:5000 to the internet via HTTPS
    tailscale --socket=/var/run/tailscaled.sock funnel --bg localhost:5000

    # Get your public HTTPS URL:
    tailscale --socket=/var/run/tailscaled.sock funnel status
    # → https://<machine-name>.<tail>.ts.net

    # Register the URLs:
    #   - Resend:   https://<tail>.ts.net/webhook
    #   - Calendly: https://<tail>.ts.net/calendly-webhook

Usage:
    python3 scripts/start_webhook.py
"""

from __future__ import annotations

import logging
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

# Ensure we use the project venv
_VENV_PY = Path(__file__).parent.parent.parent / ".venv" / "bin" / "python3"
if _VENV_PY.exists() and sys.executable != str(_VENV_PY):
    result = subprocess.run([str(_VENV_PY), __file__] + sys.argv[1:])
    raise SystemExit(result.returncode)

# Add project root to path
_root = Path(__file__).parent.parent.parent
if str(_root) not in sys.path:
    sys.path.insert(0, str(_root))

from dotenv import load_dotenv

load_dotenv(Path(__file__).parent.parent.parent / ".env")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)-8s %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
log = logging.getLogger(__name__)

HOST = os.getenv("FLASK_HOST", "0.0.0.0")
PORT = int(os.getenv("FLASK_PORT", "5000"))
DEBUG = os.getenv("FLASK_DEBUG", "false").lower() == "true"
TAILSCALE_FUNNEL_URL = os.getenv("TAILSCALE_FUNNEL_URL", "").rstrip("/")


def _check_tailscale() -> bool:
    """Check if Tailscale daemon is running."""
    tailscale = shutil.which("tailscale")
    if not tailscale:
        log.warning("tailscale binary not found in PATH")
        return False
    try:
        result = subprocess.run(
            [tailscale, "status"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        if result.returncode == 0 and "running" in result.stdout.lower():
            log.info("Tailscale daemon is running")
            return True
        log.warning(f"Tailscale daemon not running: {result.stdout.strip()}")
        return False
    except (subprocess.TimeoutExpired, FileNotFoundError) as exc:
        log.warning(f"Cannot check Tailscale status: {exc}")
        return False


def _ensure_funnel() -> bool:
    """Ensure Tailscale Funnel is active for localhost:PORT.

    Starts the funnel if not already running. Returns True if funnel is reachable.
    """
    if not TAILSCALE_FUNNEL_URL:
        log.warning("TAILSCALE_FUNNEL_URL not set — skipping Funnel setup")
        return False

    tailscale = shutil.which("tailscale")
    if not tailscale:
        log.warning("tailscale binary not found — cannot manage Funnel")
        return False

    # Check current funnel status
    try:
        result = subprocess.run(
            [tailscale, "funnel", "status"],
            capture_output=True,
            text=True,
            timeout=10,
        )
        funnel_output = result.stdout + result.stderr

        # Check if funnel is already serving our port
        if f"localhost:{PORT}" in funnel_output or f"127.0.0.1:{PORT}" in funnel_output:
            log.info(f"Tailscale Funnel already active for localhost:{PORT}")
            return True

        # Funnel not active — try to start it
        log.info("Tailscale Funnel not active — starting...")
        try:
            start_result = subprocess.run(
                [tailscale, "funnel", "--bg", f"localhost:{PORT}"],
                capture_output=True,
                text=True,
                timeout=30,
            )
            if start_result.returncode == 0:
                log.info(f"Funnel started — {TAILSCALE_FUNNEL_URL}")
                time.sleep(2)
                return True
            log.error(f"Funnel start failed: {start_result.stderr.strip()}")
            return False
        except (subprocess.TimeoutExpired, FileNotFoundError) as exc:
            log.error(f"Funnel start error: {exc}")
            return False

    except subprocess.TimeoutExpired:
        log.warning("Tailscale funnel status check timed out")
        return False


def _health_check(url: str, timeout: int = 10) -> bool:
    """Verify the webhook server is reachable via the Funnel URL."""
    import requests

    try:
        resp = requests.get(f"{url}/health", timeout=timeout)
        if resp.status_code == 200:
            log.info(f"Health check OK — {url}/health")
            return True
        log.warning(f"Health check returned status {resp.status_code}")
        return False
    except Exception as exc:
        log.warning(f"Health check failed — {url}/health unreachable: {exc}")
        return False


def main() -> None:
    from email_bud.webhooks import app

    log.info(f"Starting webhook server on {HOST}:{PORT}")
    log.info(f"Debug mode: {DEBUG}")
    log.info("Routes:")
    log.info("  POST /webhook            — Resend email events (replies, bounces, opens, clicks)")
    log.info("  POST /calendly-webhook   — Calendly booking events → moves lead to SQL")
    log.info("  POST /unsubscribe        — List-Unsubscribe-Post clicks (Gmail/Yahoo compliance)")
    log.info("  GET  /health             — Health check")
    log.info("  GET  /track/open/<id>    — Email open tracking pixel")
    log.info("")
    log.info("Webhook redundancy: all payloads are also written to:")
    log.info("  ~/Desktop/system/email_bud/data/webhook_log.jsonl")
    log.info("")

    # Tailscale Funnel setup
    ts_ok = _check_tailscale()
    if ts_ok:
        funnel_ok = _ensure_funnel()
        if funnel_ok and TAILSCALE_FUNNEL_URL:
            log.info(f"Webhook URL: {TAILSCALE_FUNNEL_URL}/webhook")
            log.info(f"Health URL:  {TAILSCALE_FUNNEL_URL}/health")
            # Defer health check — Flask isn't running yet
            import atexit
            import threading

            def _deferred_health_check() -> None:
                time.sleep(5)
                _health_check(TAILSCALE_FUNNEL_URL)

            t = threading.Thread(target=_deferred_health_check, daemon=True)
            t.start()
        else:
            log.warning(f"Funnel not active — webhook may be unreachable")
            log.warning("Start manually: tailscale funnel --bg localhost:5000")
    elif TAILSCALE_FUNNEL_URL:
        log.warning("Tailscale daemon not running — webhook will only be reachable locally")
        log.warning("Start Tailscale, then: tailscale funnel --bg localhost:5000")
    else:
        log.info("No TAILSCALE_FUNNEL_URL configured — local-only mode")

    # Clean up stale cloudflared PID if present
    cloudflared_pid = Path(_root) / "email_bud" / "data" / "cloudflared.pid"
    if cloudflared_pid.exists():
        log.info(f"Removing stale cloudflared PID file: {cloudflared_pid}")
        cloudflared_pid.unlink(missing_ok=True)

    app.run(host=HOST, port=PORT, debug=DEBUG, threaded=True)


if __name__ == "__main__":
    main()
