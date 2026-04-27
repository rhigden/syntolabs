"""Screen protocol and validation helpers for the TUI shell."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from rich.console import Console


@runtime_checkable
class Screen(Protocol):
    """Duck-typed screen contract.

    Any object with ``render(console)`` and ``handle_key(key)`` methods
    satisfies the protocol — no base class required.
    """

    def render(self, console: "Console") -> None:
        """Draw the screen's content to the Rich console."""
        ...

    def handle_key(self, key: str) -> "Screen | None | str":
        """Handle a keypress.

        Returns:
            None          — no navigation change
            "pop"         — dismiss this screen (go back)
            Screen        — push a new screen onto the stack
        """
        ...


# Sentinel used when no screen is active
NoScreen = object()


def validate_screen(screen: object) -> None:
    """Validate that ``screen`` satisfies the Screen protocol.

    Raises TypeError at construction time (not at call time) for early
    feedback on typos or missing methods.

    handle_enter is optional but, if present on the concrete type, must be
    callable with a (Console) signature (e.g. LauncherScreen uses it).
    """
    if not isinstance(screen, Screen):
        raise TypeError(
            f"screen {screen!r} does not implement the Screen protocol. "
            f"Required: render(console) and handle_key(key) methods."
        )
    # handle_enter is optional but, if declared, must be callable
    if hasattr(type(screen), "handle_enter"):
        handle_enter = getattr(screen, "handle_enter")
        if not callable(handle_enter):
            raise TypeError(
                f"screen {screen!r} declares handle_enter but it is not callable."
            )
