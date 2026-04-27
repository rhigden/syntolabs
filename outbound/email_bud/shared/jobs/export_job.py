"""ExportJob — runs CSV export in a daemon background thread.

Output is captured line-by-line and streamed back to the shell's main loop
via a queue.Queue.
"""

from __future__ import annotations

import csv
import queue
import threading
from pathlib import Path

from email_bud.data import get_all_leads


class ExportJob:
    """Background export job that streams progress via queue.Queue.

    The shell calls ``read_pending_output()`` each iteration to display
    progress lines without blocking.  The thread is a daemon so it will
    not block shell exit.
    """

    def __init__(self, output_path: str = "data/leads-exported.csv") -> None:
        self._output_path = Path(output_path)
        self._queue: queue.Queue[str] = queue.Queue()
        self._thread: threading.Thread | None = None
        self._done = threading.Event()

    # ─── public API ────────────────────────────────────────────────────────────

    def start(self) -> None:
        """Launch the background thread. Idempotent."""
        if self._thread is not None:
            return
        self._thread = threading.Thread(target=self._run, daemon=True, name="ExportJob")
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
        try:
            leads = get_all_leads()
            self._queue.put(f"Exporting {len(leads)} leads...")
            out_path = self._output_path
            with open(out_path, "w", newline="") as f:
                if leads:
                    writer = csv.DictWriter(f, fieldnames=leads[0].keys(), quoting=csv.QUOTE_ALL)
                    writer.writeheader()
                    writer.writerows(leads)
            self._queue.put(f"[green]Exported {len(leads)} leads to {out_path}[/green]")
        except Exception as exc:
            self._queue.put(f"[red]ExportJob error: {exc}[/red]")
        finally:
            self._done.set()
