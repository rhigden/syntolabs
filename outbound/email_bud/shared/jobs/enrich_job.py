"""EnrichJob — runs scripts/enrich_leads.py in a daemon background thread.

Output is captured line-by-line from the subprocess stdout/stderr and streamed
back to the shell's main loop via a queue.Queue.
"""

from __future__ import annotations

import queue
import subprocess
import threading
from pathlib import Path


class EnrichJob:
    """Background enrichment job that streams output via queue.Queue.

    The shell calls ``read_pending_output()`` each iteration to display
    progress lines without blocking.  The thread is a daemon so it will
    not block shell exit.
    """

    def __init__(self, max_leads: int = 20) -> None:
        self.max_leads = max_leads
        self._queue: queue.Queue[str] = queue.Queue()
        self._thread: threading.Thread | None = None
        self._done = threading.Event()

    # ─── public API ─────────────────────────────────────────────────────────

    def start(self) -> None:
        """Launch the background thread. Idempotent."""
        if self._thread is not None:
            return
        self._thread = threading.Thread(
            target=self._run, daemon=True, name="EnrichJob"
        )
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
        """True once the thread has finished."""
        return self._done.is_set()

    # ─── background thread ──────────────────────────────────────────────────

    def _run(self) -> None:
        try:
            script = (
                Path(__file__).resolve().parents[3] / "email_bud" / "cli" / "enrich_leads.py"
            )
            proc = subprocess.Popen(
                [script, "--max", str(self.max_leads)],
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
            )
            assert proc.stdout is not None
            for line in proc.stdout:
                self._queue.put(line.rstrip())
            proc.wait()
        except Exception as exc:
            self._queue.put(f"[red]EnrichJob error: {exc}[/red]")
        finally:
            self._done.set()
