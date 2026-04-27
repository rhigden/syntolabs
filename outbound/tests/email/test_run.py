import subprocess
import sys
from unittest.mock import patch
from io import StringIO

def test_unknown_command_does_not_silently_fail():
    """An unknown command prints error to stderr, not silent no-op."""
    from email_bud.run import main

    with patch("sys.stderr", new_callable=StringIO) as mock_stderr:
        with patch("sys.argv", ["email_bud/run.py", "unknown_cmd"]):
            try:
                main()
            except SystemExit:
                pass
            output = mock_stderr.getvalue()
    # argparse prints error to stderr for unknown commands
    assert "invalid choice" in output
    assert "unknown_cmd" in output


def test_run_without_args_launches_tui():
    """Running without a subcommand opens the TUI launcher."""
    result = subprocess.run(
        [sys.executable, "email_bud/run.py"],
        input="q\n", capture_output=True, text=True, timeout=5
    )
    # Launcher shows SYNTO LABS header and exits cleanly on 'q'
    assert "SYNTO LABS" in result.stdout
    assert result.returncode == 0

def test_run_help_shows_subcommands():
    result = subprocess.run(
        [sys.executable, "email_bud/run.py", "--help"],
        capture_output=True, text=True
    )
    assert "send" in result.stdout
    assert "status" in result.stdout
