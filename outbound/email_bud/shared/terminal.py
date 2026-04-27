"""Shared terminal utilities for interactive TUIs — raw mode, alternate screen, key reading."""

import os
import sys
from typing import TYPE_CHECKING, Any, Literal

if TYPE_CHECKING:
    import termios
    from rich.console import Console


# ANSI escape sequences
ALT_ON = "\x1b[?1049h"
ALT_OFF = "\x1b[?1049l"
CLEAR = "\x1b[2J"
HOME = "\x1b[H"


def enter_raw_mode() -> tuple[Any, bool]:
    """Enter raw mode on stdin. Returns (old_termios, is_tty)."""
    import termios

    fd = sys.stdin.fileno()
    if not os.isatty(fd):
        return None, False
    old = termios.tcgetattr(fd)
    new = old[:]
    new[3] = new[3] & ~(termios.ICANON | termios.ECHO | termios.IEXTEN)
    new[6][termios.VMIN] = 1
    new[6][termios.VTIME] = 0
    termios.tcsetattr(fd, termios.TCSANOW, new)
    return old, True


def exit_raw_mode(old_term: Any, is_tty: bool) -> None:
    """Restore terminal to prior state."""
    import termios

    if not is_tty or old_term is None:
        return
    fd = sys.stdin.fileno()
    try:
        termios.tcsetattr(fd, termios.TCSADRAIN, old_term)
    except termios.error:
        try:
            termios.tcsetattr(fd, termios.TCSANOW, old_term)
        except termios.error:
            pass


def enter_altscreen() -> None:
    sys.stdout.write(ALT_ON)
    sys.stdout.flush()


def exit_altscreen() -> None:
    sys.stdout.write(ALT_OFF + CLEAR + HOME)
    sys.stdout.flush()


def clear_screen() -> None:
    sys.stdout.write(CLEAR + HOME)
    sys.stdout.flush()


def read_key() -> Literal["up", "down", "left", "right", "enter", "q"] | str:
    """Read a key from raw-mode stdin. Returns direction, enter, q, or raw char."""
    fd = sys.stdin.fileno()
    ch = os.read(fd, 1).decode("utf-8", errors="replace")
    if ch == "\x1b":
        seq = os.read(fd, 2).decode("utf-8", errors="replace")
        if seq == "[D":
            return "left"
        elif seq == "[C":
            return "right"
        elif seq == "[A":
            return "up"
        elif seq == "[B":
            return "down"
        return ch
    elif ch == "\r" or ch == "\n":
        return "enter"
    elif ch == "q":
        return "q"
    # Drain rest of line for non-special keys
    _drain_rest_of_line(fd)
    return ch


def _drain_rest_of_line(fd: int, timeout: float = 0.1) -> None:
    """Drain remaining chars on current line from raw-mode stdin.

    Uses a timeout to avoid hanging indefinitely if stdin is a pipe
    that never delivers a newline or EOF.
    """
    import select
    import time as _time

    deadline = _time.monotonic() + timeout
    while _time.monotonic() < deadline:
        if select.select([fd], [], [], 0.01)[0]:
            ch = os.read(fd, 1)
            if ch == b"":
                break
        else:
            break  # timeout


class TerminalContext:
    """Context manager owning raw mode and altscreen lifecycle.

    Guarantees terminal cleanup even if an exception escapes the body.
    Nested try/finally ensures exit_altscreen cannot be skipped by a raised
    exception inside exit_raw_mode.
    """

    def __init__(self, console: "Console") -> None:
        self._console = console
        self._old_term: Any = None
        self._is_tty: bool = False

    def __enter__(self) -> "TerminalContext":
        self._old_term, self._is_tty = enter_raw_mode()
        enter_altscreen()
        return self

    def __exit__(self, *exc_info: object) -> None:
        try:
            exit_altscreen()
        finally:
            exit_raw_mode(self._old_term, self._is_tty)
