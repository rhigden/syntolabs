#!/usr/bin/env python3
"""Syntolabs Email CLI — unified command dispatch.

Single entry point for all operations:
  - TUI:        launch, status, leads, lead, preview, send
  - Cron:       run <job> [args...]   (what OpenClaw calls)
  - Agent:      agent <tool> [kwargs...]
  - Batch:      metrics, enrich, export

All cron/agent scripts are dispatched through `run.py` so OpenClaw
never needs to know the internal file layout.
"""

from __future__ import annotations

import argparse
import importlib
import json
import sys
from pathlib import Path

_root = str(Path(__file__).parent.parent)
if _root not in sys.path:
    sys.path.insert(0, _root)

from email_bud.shared.cache import DataCache

# ── Command map ───────────────────────────────────────────────────────────────
# Maps the name OpenClaw uses → (module, function) for `run <name>` dispatch.

_CRON_SCRIPTS: dict[str, tuple[str, str]] = {
    "send-drip":              ("email_bud.cli.send_drip",             "main"),
    "reply-handler":          ("email_bud.cli.reply_handler",         "main"),
    "ooo-followup":          ("email_bud.cli.ooo_followup",         "main"),
    "replay-webhooks":        ("email_bud.cli.replay_webhooks",       "main"),
    "audit-reminder":         ("email_bud.cli.audit_reminder",       "main"),
    "stale-check":            ("email_bud.cli.stale_check",          "main"),
    "proposal-followup":      ("email_bud.cli.proposal_followup",     "main"),
    "nurture-cold-leads":     ("email_bud.cli.nurture_cold_leads",   "main"),
    "ugc-collect":            ("email_bud.cli.ugc_collect",          "main"),
    "rescore-leads":           ("email_bud.cli.rescore_leads",        "main"),
    "client-report-monitor":   ("email_bud.cli.client_report_monitor","main"),
    "client-report-delivery":  ("email_bud.cli.client_report_delivery","main"),
    "send-metrics-digest":     ("email_bud.cli.send_metrics_digest",  "main"),
    "reply-archive":           ("email_bud.cli.reply_archive",        "run"),
    "intent-signal":           ("email_bud.cli.intent_signal",        "run"),
    "preflight":               ("email_bud.cli.preflight",           "main"),
    "enrich-leads":            ("email_bud.cli.enrich_leads",        "main"),
    "enrich-timezones":        ("email_bud.cli.enrich_timezones",     "process_leads"),
    "export-crm":              ("email_bud.cli.export_crm",          "main"),
    "welcome-sequence":        ("email_bud.cli.welcome_sequence",     "main"),
    "proposal-machine":         ("email_bud.cli.proposal_machine",    "main"),
    "generate-audit-brief":    ("email_bud.cli.generate_audit_brief","main"),
    "sync-workspace-skills":   ("email_bud.cli.sync_workspace_skills","sync"),
}

# ── Helpers ───────────────────────────────────────────────────────────────────

def _pprint(obj: object, indent: int = 0) -> None:
    """Pretty-print for non-JSON output."""
    prefix = "  " * indent
    if isinstance(obj, dict):
        for k, v in obj.items():
            if isinstance(v, (dict, list)):
                print(f"{prefix}{k}:")
                _pprint(v, indent + 1)
            else:
                print(f"{prefix}{k}: {v}")
    elif isinstance(obj, list):
        for i, item in enumerate(obj):
            print(f"{prefix}[{i}]")
            _pprint(item, indent + 1)
    else:
        print(f"{prefix}{obj}")


def _build_argv(script_name: str, extra: list[str]) -> tuple[list[str], bool]:
    """Build sys.argv for a target script, stripping --json and --no-json flags.

    Returns (script_argv, json_output).
    --json enables JSON output; --no-json forces text output.
    """
    json_flag = "--json" in extra
    filtered = [a for a in extra if a not in ("--json", "--no-json")]
    return ([script_name] + filtered, json_flag)


# ── Run dispatcher ─────────────────────────────────────────────────────────────

def _run_cron_command(name: str, extra_args: list[str]) -> None:
    """Import and run a cron script with sys.argv patched."""
    if name not in _CRON_SCRIPTS:
        sys.exit(f"Unknown cron command: {name}. Run `emailbud list`.")

    module_path, fn_name = _CRON_SCRIPTS[name]
    script_name = module_path.rsplit(".", 1)[-1] + ".py"
    argv, json_output = _build_argv(script_name, extra_args)
    if json_output and name == "preflight":
        argv.append("--json")

    original_argv = sys.argv
    sys.argv = argv

    exit_code = 0
    error_msg: str | None = None

    try:
        mod = importlib.import_module(module_path)
        fn = getattr(mod, fn_name, None)
        if fn is None:
            fn = getattr(mod, "main", getattr(mod, "run", None))
        if fn is None:
            raise AttributeError(f"No entry point in {module_path}")
        ret = fn()
        if isinstance(ret, int):
            exit_code = ret
    except SystemExit as e:
        exit_code = e.code if isinstance(e.code, int) else 0
    except Exception as e:
        error_msg = str(e)
        exit_code = 1
    finally:
        sys.argv = original_argv

    if json_output and not (json_output and name == "preflight"):
        response = {"ok": exit_code == 0, "exit_code": exit_code}
        if error_msg:
            response["error"] = error_msg
        sys.stdout.write(json.dumps(response, indent=2) + "\n")
        sys.stdout.flush()
    elif error_msg:
        print(f"[emailbud] ERROR: {error_msg}", file=sys.stderr)

    sys.exit(exit_code)


# ── Agent tools ────────────────────────────────────────────────────────────────

def _run_agent_command(tool: str, kwargs_list: list[str]) -> None:
    """Call an agent_tools function."""
    from email_bud import agent_tools as at

    if not hasattr(at, tool):
        available = [n for n in dir(at) if not n.startswith("_")]
        sys.exit(f"Unknown tool: {tool}. Available: {', '.join(available)}")

    fn = getattr(at, tool)
    import inspect
    sig = inspect.signature(fn)
    params = list(sig.parameters.keys())

    # --json is stripped from kwargs_list by main() before calling this
    call_kwargs: dict = {}
    i = 0
    while i < len(kwargs_list):
        arg = kwargs_list[i]
        if "=" in arg:
            k, v = arg.split("=", 1)
            call_kwargs[k] = v
        elif i < len(params):
            call_kwargs[params[i]] = arg
        i += 1

    try:
        result = fn(**call_kwargs)
    except TypeError as e:
        sys.exit(f"Argument error for {tool}: {e}")

    sys.stdout.write(json.dumps(result, indent=2) + "\n")
    sys.stdout.flush()


# ── TUI helpers ───────────────────────────────────────────────────────────────

def _run_tui(screen_class: type, **screen_kwargs: object) -> None:
    from email_bud.shell_main import TUIShell
    shell = TUIShell(initial_screen=screen_class(**screen_kwargs))
    shell.run()


def _tui_cache() -> DataCache:
    cache = DataCache()
    cache.load()
    return cache


def _run_tui_launcher() -> None:
    from email_bud.shell_main import TUIShell
    shell = TUIShell()
    shell.run()


# ── Main ──────────────────────────────────────────────────────────────────────

def _list_commands(json_output: bool) -> None:
    groups = {
        "cron":   sorted(_CRON_SCRIPTS.keys()),
        "agent":  sorted(["system_status", "lead_card", "sequence_state",
                          "send_sequence_step", "safe_actions"]),
        "tui":    ["launch", "status", "leads", "lead", "preview", "send", "preflight"],
        "batch":  ["metrics", "enrich", "export", "mark-replied"],
    }
    if json_output:
        sys.stdout.write(json.dumps(groups, indent=2) + "\n")
    else:
        print("Cron commands (run <name>):")
        for cmd in groups["cron"]:
            print(f"  emailbud run {cmd}")
        print("\nAgent tools (agent <tool> [kwargs...]):")
        for t in groups["agent"]:
            print(f"  emailbud agent {t}")
        print("\nTUI commands:")
        for cmd in groups["tui"]:
            print(f"  emailbud {cmd}")
        print("\nBatch commands:")
        for cmd in groups["batch"]:
            print(f"  emailbud {cmd}")


def main() -> None:
    parser = argparse.ArgumentParser(prog="emailbud")
    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # ── run <cron-command> [args...] ─────────────────────────────────────
    # REMAINDER captures everything after job, including --json flags
    p_run = subparsers.add_parser("run", help="Run a cron/automation command")
    p_run.add_argument("job", help="Command name (e.g. send-drip, reply-handler)")
    p_run.add_argument("args", nargs=argparse.REMAINDER, default=[])

    # ── agent <tool> [kwargs...] ──────────────────────────────────────────
    p_agent = subparsers.add_parser("agent", help="Call an agent tool directly")
    p_agent.add_argument("tool", help="Function name (e.g. system_status)")
    p_agent.add_argument("kwargs", nargs=argparse.REMAINDER, default=[])

    # ── list ────────────────────────────────────────────────────────────────
    subparsers.add_parser("list", help="List available commands")

    # ── TUI commands ──────────────────────────────────────────────────────
    subparsers.add_parser("launch", help="Open interactive TUI launcher")
    subparsers.add_parser("status", help="Pipeline + funnel dashboard")
    p = subparsers.add_parser("leads", help="List leads")
    p.add_argument("--step", type=int)
    p.add_argument("--due", action="store_true")
    p.add_argument("--mql")
    p.add_argument("--pipeline")
    p.add_argument("--limit", type=int, default=20)
    p = subparsers.add_parser("lead", help="Inspect one lead")
    p.add_argument("id", type=int)
    p = subparsers.add_parser("preview", help="Preview emails")
    p.add_argument("--step", type=int)
    p.add_argument("--max", type=int, default=10)
    p = subparsers.add_parser("send", help="Send emails (stepped confirm)")
    p.add_argument("--max", type=int, default=50)

    # ── Batch commands ─────────────────────────────────────────────────────
    p = subparsers.add_parser("metrics", help="Engagement + A/B stats")
    p = subparsers.add_parser("enrich", help="Enrich leads")
    p.add_argument("--max", type=int, default=20)
    p = subparsers.add_parser("export", help="Export CSV")
    p.add_argument("--format", default="csv")
    p = subparsers.add_parser("mark-replied", help="Mark lead as replied")
    p.add_argument("id", type=int)

    # ── preflight ───────────────────────────────────────────────────────────
    p = subparsers.add_parser("preflight", help="Send-readiness checklist")
    p.add_argument("--json", action="store_true", help="JSON output")
    p.add_argument("--strict", action="store_true", help="Treat warnings as failures")

    args = parser.parse_args()

    # ── Dispatch ────────────────────────────────────────────────────────────
    if args.command == "run":
        _run_cron_command(args.job, args.args)
        return

    if args.command == "agent":
        # Strip --json from kwargs before calling
        kwargs = [a for a in args.kwargs if a not in ("--json", "--no-json")]
        json_output = "--json" in args.kwargs
        fn = getattr(__import__("email_bud", fromlist=["agent_tools"]), "agent_tools")
        if not hasattr(fn, args.tool):
            available = [n for n in dir(fn) if not n.startswith("_")]
            sys.exit(f"Unknown tool: {args.tool}. Available: {', '.join(available)}")
        tool_fn = getattr(fn, args.tool)
        import inspect as _insp
        sig = _insp.signature(tool_fn)
        params = list(sig.parameters.keys())
        call_kwargs: dict = {}
        i = 0
        while i < len(kwargs):
            arg = kwargs[i]
            if "=" in arg:
                k, v = arg.split("=", 1)
                call_kwargs[k] = v
            elif i < len(params):
                call_kwargs[params[i]] = arg
            i += 1
        try:
            result = tool_fn(**call_kwargs)
        except TypeError as e:
            sys.exit(f"Argument error for {args.tool}: {e}")
        if json_output:
            sys.stdout.write(json.dumps(result, indent=2) + "\n")
        else:
            _pprint(result)
        return

    if args.command == "list":
        _list_commands(False)
        return

    # TUI commands
    if args.command == "launch":
        _run_tui_launcher()
        return

    if args.command == "status":
        from email_bud.shell.screens import StatusScreen
        _run_tui(StatusScreen, cache=_tui_cache())
        return

    if args.command == "leads":
        from email_bud.shell.screens import LeadsScreen
        from email_bud.shell.screens.leads import LeadsState
        state = LeadsState(
            filter_step=args.step,
            filter_due=args.due,
            filter_mql=args.mql,
            filter_pipeline=args.pipeline,
            limit=args.limit,
        )
        _run_tui(LeadsScreen, cache=_tui_cache(), initial_state=state)
        return

    if args.command == "lead":
        from email_bud.shell.screens import LeadDetailScreen
        _run_tui(LeadDetailScreen, cache=_tui_cache(), lead_id=args.id)
        return

    if args.command == "preview":
        from email_bud.shell.screens import PreviewScreen
        _run_tui(PreviewScreen, cache=_tui_cache(), step_filter=args.step, max_count=args.max)
        return

    if args.command == "send":
        from email_bud.shell.screens import SendDiscoverScreen
        from email_bud.shell.screens.send_state import SendFlowState
        from email_bud.shared.base import is_dry_run
        _run_tui(SendDiscoverScreen, cache=_tui_cache(), state=SendFlowState(max_leads=args.max, dry_run=is_dry_run()))
        return

    # Batch commands
    if args.command == "metrics":
        from email_bud.commands import metrics
        metrics.run(args)
        return

    if args.command == "enrich":
        from email_bud.commands import enrich
        enrich.run(args)
        return

    if args.command == "export":
        from email_bud.commands import export
        export.run(args)
        return

    if args.command == "mark-replied":
        from email_bud.commands import mark_replied
        mark_replied.run(args)
        return

    if args.command == "preflight":
        from email_bud.cli import preflight as _preflight
        raise SystemExit(_preflight.run(strict=args.strict, json_output=args.json))

    parser.print_help()


if __name__ == "__main__":
    main()
