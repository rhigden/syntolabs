# tests/email/commands/test_launch.py
def test_launch_uses_shared_terminal_utilities():
    """launch.py delegates terminal operations to shared/terminal.py."""
    import pathlib
    source = pathlib.Path("/Users/guestr/Desktop/system/email_bud/commands/launch.py").read_text()
    # Should use shared terminal utilities, not inline termios code
    assert "enter_raw_mode" in source
    assert "exit_raw_mode" in source
    assert "enter_altscreen" in source
    assert "exit_altscreen" in source
    assert "read_key" in source
    # No inline termios raw mode setup (should be in shared/terminal.py)
    assert "termios.tcgetattr" not in source
    assert "ICANON" not in source


def test_launch_no_emoji_in_plain_warnings():
    """Menu items use emoji in Rich markup, not in plain-text error messages."""
    import pathlib
    source = pathlib.Path("/Users/guestr/Desktop/system/email_bud/commands/launch.py").read_text()
    # LAUNCHER_ITEMS emoji are in Rich markup (Table cells) — acceptable
    # Check no plain-text emoji warnings remain (the old terminal-restore warning)
    assert "⚠" not in source
