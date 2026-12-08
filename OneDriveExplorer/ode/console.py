from __future__ import annotations

import shutil
import sys
from dataclasses import dataclass
from typing import Any
import logging


@dataclass(frozen=True)
class ConsoleStatus:
    message: str


@dataclass(frozen=True)
class ConsoleProgress:
    total: Any
    count: Any
    status: str = ""


@dataclass(frozen=True)
class ConsoleMessage:
    message: str


@dataclass(frozen=True)
class ConsoleClear:
    pass


@dataclass(frozen=True)
class ConsoleLog:
    message: str


class QueueConsoleLogHandler(logging.Handler):
    """Route live CLI logging through the console event queue.

    The main thread remains the only owner of stdout; worker threads may emit
    log records without corrupting the mutable progress/status line.
    """

    def __init__(self, event_queue, level=logging.DEBUG):
        super().__init__(level=level)
        self.event_queue = event_queue

    def emit(self, record):
        try:
            # Some high-volume debug records are valuable in the saved debug
            # log but would make the live terminal unusable.  Producers can
            # mark those records with ``extra={"console_silent": True}``.
            if getattr(record, "console_silent", False):
                return
            self.event_queue.put(ConsoleLog(self.format(record)))
        except Exception:
            self.handleError(record)


class ConsoleProgressRenderer:
    """Own the single mutable console status line used by the CLI.

    Worker threads never write progress directly to stdout.  They enqueue one of
    the events above and the main thread renders it here.  This prevents spinner,
    parser progress bars, and result messages from overwriting one another.
    """

    _SPINNER = "|/-\\"

    def __init__(self, stream=None):
        self.stream = stream or sys.stdout
        self._last_width = 0
        self._mode: str | None = None
        self._status = ""
        self._spinner_index = 0
        self._current_line = ""

    def _terminal_width(self) -> int:
        return max(40, shutil.get_terminal_size((100, 20)).columns)

    def _fit(self, text: str) -> str:
        # Keep the mutable status on exactly one physical console line.  The old
        # renderer could exceed the terminal width and wrap; subsequent carriage
        # returns then overwrote only the final wrapped line.
        width = self._terminal_width()
        if len(text) < width:
            return text
        if width <= 4:
            return text[:width]
        return text[: width - 4] + "..."

    def _write_current_line(self, text: str) -> None:
        text = self._fit(str(text).replace("\n", " ").replace("\r", " "))
        padding = " " * max(0, self._last_width - len(text))
        self.stream.write("\r" + text + padding)
        self.stream.flush()
        self._last_width = len(text)
        self._current_line = text

    def finish_line(self) -> None:
        if self._last_width:
            self.stream.write("\n")
            self.stream.flush()
        self._last_width = 0
        self._mode = None
        self._status = ""
        self._current_line = ""

    def clear_line(self) -> None:
        if self._last_width:
            self.stream.write("\r" + (" " * self._last_width) + "\r")
            self.stream.flush()
        self._last_width = 0
        self._mode = None
        self._status = ""
        self._current_line = ""

    def _format_progress(self, total: Any, count: Any, status: str) -> str:
        try:
            total_value = float(total)
            count_value = float(count)
        except (TypeError, ValueError):
            return status

        if total_value <= 0:
            return status

        percent = max(0.0, min(100.0, (count_value / total_value) * 100.0))
        width = self._terminal_width()
        pct = f"{percent:5.1f}%"

        # Reserve a useful but bounded bar.  Status is truncated to whatever is
        # left so the rendered line can never wrap.
        bar_len = min(30, max(10, width // 4))
        fixed = bar_len + len(pct) + 7  # brackets + spaces + ellipsis
        status_room = max(0, width - fixed - 1)
        status_text = str(status).replace("\n", " ").replace("\r", " ")
        if len(status_text) > status_room:
            if status_room > 3:
                status_text = status_text[: status_room - 3] + "..."
            else:
                status_text = status_text[:status_room]

        filled = int(round(bar_len * percent / 100.0))
        bar = "=" * filled + "-" * (bar_len - filled)
        return f"[{bar}] {pct} ...{status_text}"

    def handle(self, event: Any) -> None:
        # Legacy strings are treated as spinner/status events so older callers
        # remain harmless during the migration.
        if isinstance(event, str):
            if event:
                event = ConsoleStatus(event)
            else:
                event = ConsoleClear()

        if isinstance(event, ConsoleStatus):
            self._mode = "status"
            self._status = event.message
            self.tick()
            return

        if isinstance(event, ConsoleProgress):
            self._mode = "progress"
            self._status = event.status
            line = self._format_progress(event.total, event.count, event.status)
            self._write_current_line(line)
            return

        if isinstance(event, ConsoleLog):
            # Print the log as a complete line, but do not immediately redraw
            # the mutable status/progress line.  The next real status/progress
            # event will repaint it.  Immediate repainting caused one duplicate
            # progress line for every debug record on large ODL workloads.
            mode = self._mode
            status = self._status
            if self._last_width:
                self.stream.write("\n")
            message = str(event.message).rstrip("\n")
            if message:
                self.stream.write(message + "\n")
                self.stream.flush()
            self._last_width = 0
            self._mode = mode
            self._status = status
            self._current_line = ""
            return

        if isinstance(event, ConsoleMessage):
            self.finish_line()
            message = str(event.message).rstrip("\n")
            if message:
                self.stream.write(message + "\n")
                self.stream.flush()
            return

        if isinstance(event, ConsoleClear):
            self.finish_line()
            return

    def tick(self) -> None:
        if self._mode != "status" or not self._status:
            return
        cursor = self._SPINNER[self._spinner_index % len(self._SPINNER)]
        self._spinner_index += 1
        self._write_current_line(f"{self._status} {cursor}")
