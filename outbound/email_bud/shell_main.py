"""TUIShell — unified TUI event loop and screen stack manager."""

from __future__ import annotations

import signal
import threading
from typing import Any

from rich.console import Console

from email_bud.shared.cache import DataCache
from email_bud.shared.screens import validate_screen
from email_bud.shared.terminal import clear_screen, read_key
from email_bud.shared.terminal import TerminalContext

from email_bud.shell.screens.launcher import LauncherScreen


class TUIShell:
    """Unified TUI shell — owns terminal context, screen stack, and event loop.

    The shell runs a single event loop that:
    - Renders the top screen on each iteration
    - Reads keys and delegates to the active screen's handle_key()
    - Manages a screen stack (push/pop)
    - Drains background job output into a stream buffer
    - Handles SIGWINCH for resize

    Launcher is always at the bottom of the stack.  ``q`` on the launcher
    exits the shell; ``q`` on any other screen pops the stack.
    """

    def __init__(
        self,
        initial_screen: "Any | None" = None,
        cache: "DataCache | None" = None,
    ) -> None:
        self._cache = cache if cache is not None else DataCache()
        self._console = Console()
        self._stack: list[Any] = []
        self._console_lock = threading.Lock()
        self._resize_pending = False
        self._interrupt_pending = False
        self._initial_screen = initial_screen

    # ─── public API ─────────────────────────────────────────────────────────

    def run(self) -> None:
        """Run the event loop. Launcher is pushed first."""
        self._cache.load()
        # Launcher always at bottom — needs cache for handle_enter()
        self._stack = [LauncherScreen(cache=self._cache)]
        if self._initial_screen is not None:
            validate_screen(self._initial_screen)
            self._stack.append(self._initial_screen)

        # Register SIGWINCH handler (Unix/macOS)
        old_int = signal.signal(signal.SIGINT, self._on_interrupt)
        old_winch = signal.signal(signal.SIGWINCH, self._on_resize)

        try:
            with TerminalContext(self._console):
                self._run_loop()
        finally:
            # Only restore if the old handler wasn't SIG_DFL (KeyboardInterrupt).
            # Restoring SIG_DFL mid-cleanup means a second SIGINT could raise
            # KeyboardInterrupt in cleanup code, killing the process.
            if old_int is not signal.SIG_DFL:
                signal.signal(signal.SIGINT, old_int)
            if old_winch is not signal.SIG_DFL:
                signal.signal(signal.SIGWINCH, old_winch)

    def push(self, screen: Any) -> None:
        """Push a screen onto the stack (validates before pushing)."""
        validate_screen(screen)
        self._stack.append(screen)

    def pop(self) -> None:
        """Pop the top screen off the stack."""
        if len(self._stack) > 1:
            self._stack.pop()

    @property
    def current_screen(self) -> Any:
        """The currently active screen (top of stack)."""
        return self._stack[-1] if self._stack else None

    @property
    def stack_depth(self) -> int:
        """Number of screens on the stack."""
        return len(self._stack)

    @property
    def screen_type(self) -> str:
        """Type name of the current screen."""
        return type(self._stack[-1]).__name__ if self._stack else "None"

    # ─── event loop ─────────────────────────────────────────────────────────

    def _run_loop(self) -> None:
        while True:
            # Handle resize: just set flag, Rich reads console size on each print
            if self._resize_pending:
                self._resize_pending = False

            clear_screen()
            top = self._stack[-1]

            # Render with console lock to prevent job output interleaving
            with self._console_lock:
                top.render(self._console)

            # Check SIGINT flag set by _on_interrupt
            if self._interrupt_pending:
                break

            key = read_key()

            # Hoist isinstance check once per iteration to reduce shotgun surgery
            _is_launcher = isinstance(top, LauncherScreen)

            # q quits the launcher; q pops any other screen
            if key == "q":
                if _is_launcher:
                    break
                self.pop()
                continue

            # Special case: Enter on launcher → handle_enter
            if key == "enter" and _is_launcher:
                next_screen = top.handle_enter(self._console)
                if next_screen is not None:
                    self.push(next_screen)
                continue

            # Handle R for launcher (launcher doesn't handle R itself)
            if _is_launcher and key == "R":
                self._cache.refresh()
                continue

            result = top.handle_key(key)

            if result == "pop":
                if _is_launcher:
                    break
                self.pop()
            elif result is not None:
                # Return value is a Screen to push
                self.push(result)

    # ─── resize handler ─────────────────────────────────────────────────────

    def _on_resize(self, signum: int, frame: Any) -> None:
        """Called on SIGWINCH. Set flag to trigger re-render on next iteration."""
        self._resize_pending = True

    def _on_interrupt(self, signum: int, frame: Any) -> None:
        """Called on SIGINT (Ctrl+C). Trigger break to ensure TerminalContext exits."""
        self._interrupt_pending = True
