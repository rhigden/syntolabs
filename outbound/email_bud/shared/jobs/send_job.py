"""SendJob — runs send_flow.execute() in a daemon background thread.

Progress output is captured via patching builtins.print and streamed back
to the shell's main loop via a queue.Queue (no builtins.print mutation on
the main thread).

.. caution::
    Patching ``builtins.print`` in a daemon thread is fragile. If Python
    interpreter shutdown occurs mid-execution (e.g., rapid Ctrl+C), the
    ``finally`` block may not run, leaving ``builtins.print`` permanently
    replaced with ``queue_print``. Additionally, if any other background
    thread calls ``print`` while ``_run()`` is executing, output is silently
    diverted to the queue. Currently only one background thread runs at a
    time, so this risk is dormant. EnrichJob and ExportJob avoid this by
    using subprocess pipes and in-process work respectively.
"""

from __future__ import annotations
import logging

import builtins
import queue
import threading
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from email_bud.commands.send_flow import execute as send_execute


class SendJob:
    """Background send job that streams progress via queue.Queue.

    The shell calls ``read_pending_output()`` each iteration to display
    progress lines without blocking.  The thread is a daemon so it will
    not block shell exit.
    """

    def __init__(self, dry_run: bool = True, max_leads: int = 50) -> None:
        # dry_run is accepted for backwards compatibility but is not used.
        # send_execute() reads is_dry_run() from the environment at execution
        # time, which is correct — the env var could change between job
        # construction and execution.
        self._max_leads = max_leads
        self._queue: queue.Queue[str] = queue.Queue()
        self._thread: threading.Thread | None = None
        self._done = threading.Event()

    # ─── public API ────────────────────────────────────────────────────────────

    def start(self) -> None:
        """Launch the background thread. Idempotent."""
        if self._thread is not None:
            return
        self._thread = threading.Thread(target=self._run, daemon=True, name="SendJob")
        self._thread.start()

    def read_pending_output(self) -> list[str]:
        """Return all buffered output lines without blocking."""
        lines: list[str] = []
        while True:
            try:
                lines.append(self._queue.get_nowait())
            except queue.Empty:
                break
        return lines

    def is_done(self) -> bool:
        """True once the thread has finished and released its resources."""
        return self._done.is_set()

    # ─── background thread ─────────────────────────────────────────────────────

    def _run(self) -> None:
        # Patch builtins.print so Rich console.print() calls in execute()
        # (which use the module-level Console() in send_flow.py) route through
        # our queue.  The finally block restores the original before the thread
        # exits, even on exception.
        _original = builtins.print

        def queue_print(*args: object, **kwargs: object) -> None:
            line = " ".join(str(a) for a in args)
            self._queue.put(line)
            # Also print to the real stdout so the output is visible if the
            # shell crashes or the queue is not drained for some reason.
            try:
                _original(*args, **kwargs)  # type: ignore[call-overload]
            except Exception:
                pass  # swallow print errors in daemon context

        builtins.print = queue_print
        try:
            # Import here so the module-level Console() in send_flow is not
            # imported until the thread runs (avoids import-time side-effects).
            from email_bud.commands.send_flow import execute as send_execute
            from email_bud.data import get_all_leads
            from email_bud.commands.send_flow import get_due_leads


            leads = get_due_leads(get_all_leads(), max_results=self._max_leads)
            send_execute(leads)
        except Exception:
            # Swallow exceptions so the thread exits cleanly.
            # The shell surfaces errors via the pending output queue.
            self._queue.put("[red]SendJob thread encountered an error.[/red]")
        finally:
            builtins.print = _original
            self._done.set()
