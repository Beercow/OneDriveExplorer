"""Thread-safe progress presentation for the desktop GUI."""
from __future__ import annotations

import threading
import time
from typing import Any


class GUIProgressController:
    """Own the shared status label/progress bar state.

    Parser workers report semantic progress here instead of touching Tk widgets
    directly.  Determinate updates are coalesced so fast parsers cannot flood
    the Tk dispatcher, while indeterminate status transitions avoid repeatedly
    restarting ttk's animation timer.
    """

    def __init__(
        self,
        root: Any,
        progress_bar: Any,
        value_label: Any,
        dispatcher: Any = None,
        min_interval: float = 0.04,
    ):
        self.root = root
        self.progress_bar = progress_bar
        self.value_label = value_label
        self.dispatcher = dispatcher
        self.min_interval = max(0.0, float(min_interval))

        self._lock = threading.Lock()
        self._pending = None
        self._flush_posted = False
        self._generation = 0
        self._requested_status = None
        self._last_draw = 0.0
        self._mode = None
        self._status = None
        self._percent = 0.0

    def status(self, text: str) -> None:
        """Show an unknown-duration stage using a stable indeterminate bar."""
        # Assign the stage generation at the call site, not later on the Tk
        # thread.  A fast worker can report determinate progress immediately
        # after this status call; tagging both sides preserves their ordering
        # even when the GUI has not drained its dispatcher queue yet.
        with self._lock:
            if text != self._requested_status:
                self._generation += 1
                self._requested_status = text
            generation = self._generation

        if self.dispatcher is not None and not self.dispatcher.on_tk_thread():
            self.dispatcher.post(self._apply_status, text, generation)
            return
        self._apply_status(text, generation)

    def progress(self, total: Any, count: Any, status: str) -> None:
        """Queue/coalesce determinate progress from any worker thread."""
        try:
            total_value = float(total)
            count_value = float(count)
        except (TypeError, ValueError):
            self.status(status)
            return

        if total_value <= 0:
            self.status(status)
            return

        percent = max(0.0, min(100.0, round(100.0 * count_value / total_value, 1)))
        if self.dispatcher is None or self.dispatcher.on_tk_thread():
            self._apply_progress(percent, status)
            return

        with self._lock:
            event = (percent, status, self._generation)
            self._pending = event
            if self._flush_posted:
                return
            self._flush_posted = True
        self.dispatcher.post(self._flush_pending)

    def progress_now(self, total: Any, count: Any, status: str) -> None:
        """Paint determinate progress immediately on Tk's owning thread.

        Tree construction uses this path because it itself runs on the Tk
        thread.  ``update_idletasks`` lets the progress bar repaint without
        entering a nested full Tk event loop.
        """
        try:
            total_value = float(total)
            count_value = float(count)
        except (TypeError, ValueError):
            self.status(status)
            return

        if total_value <= 0:
            self.status(status)
            return

        percent = max(0.0, min(100.0, round(100.0 * count_value / total_value, 1)))

        # Rendering work (tree insertion, FileUsage population, thumbnails)
        # happens on Tk's owning thread and can report progress much faster
        # than a monitor can repaint.  Repainting every callback makes the bar
        # visibly stutter and also steals time from the render itself.  Limit
        # forced idle paints to the same cadence used for worker progress, while
        # still painting a new stage and the final 100% immediately.
        now = time.monotonic()
        same_stage = self._mode == "determinate" and self._status == status
        if (
            same_stage
            and percent < 100.0
            and (now - self._last_draw) < self.min_interval
        ):
            return

        self._apply_progress(percent, status, force=True)
        try:
            self.root.update_idletasks()
        except Exception:
            pass

    def reset(self, text: str | None = None) -> None:
        """Stop animation and return the bar to a neutral determinate state."""
        if self.dispatcher is not None and not self.dispatcher.on_tk_thread():
            self.dispatcher.post(self.reset, text)
            return
        try:
            self.progress_bar.stop()
            self.progress_bar.configure(mode="determinate")
            self.progress_bar["value"] = 0
        except Exception:
            pass
        if text is not None:
            try:
                self.value_label["text"] = text
            except Exception:
                pass
        self._mode = "determinate"
        self._status = text
        self._percent = 0.0
        self._last_draw = time.monotonic()
        with self._lock:
            self._pending = None
            self._flush_posted = False
            self._requested_status = text

    def _apply_status(self, text: str, generation: int | None = None) -> None:
        # A semantic stage transition invalidates only delayed determinate
        # updates from an *older* stage.  Progress reported after this status
        # call carries the same generation and must survive even if the worker
        # outruns Tk's dispatcher.
        with self._lock:
            if generation is None:
                generation = self._generation
            if generation < self._generation:
                return
            if self._pending is not None:
                pending_generation = self._pending[2]
                if pending_generation < generation:
                    self._pending = None

        # Repeating the same status should not restart ttk's animation timer.
        if self._mode == "indeterminate" and self._status == text:
            try:
                self.value_label["text"] = text
            except Exception:
                pass
            return

        try:
            self.progress_bar.stop()
            self.progress_bar.configure(mode="indeterminate")
            self.progress_bar["value"] = 0
            self.value_label["text"] = text
            self.progress_bar.start()
        except Exception:
            pass
        self._mode = "indeterminate"
        self._status = text
        self._percent = 0.0
        self._last_draw = time.monotonic()

    def _flush_pending(self) -> None:
        now = time.monotonic()
        elapsed = now - self._last_draw
        if elapsed < self.min_interval:
            delay_ms = max(1, int((self.min_interval - elapsed) * 1000))
            try:
                self.root.after(delay_ms, self._flush_pending)
                return
            except Exception:
                pass

        with self._lock:
            event = self._pending
            self._pending = None
            self._flush_posted = False
            current_generation = self._generation

        if event is not None:
            percent, status, generation = event
            if generation == current_generation:
                self._apply_progress(percent, status)

    def _apply_progress(self, percent: float, status: str, force: bool = False) -> None:
        # Never let stale updates move a single stage backwards.  A new status
        # is a new determinate operation and may legitimately restart at 0.
        if self._mode == "determinate" and self._status == status and percent < self._percent:
            percent = self._percent

        if not force and self._mode == "determinate" and self._status == status and percent == self._percent:
            return

        try:
            # ``stop`` is essential when transitioning from an indeterminate
            # stage; ttk otherwise keeps its automatic step timer alive.
            self.progress_bar.stop()
            self.progress_bar.configure(mode="determinate", maximum=100)
            self.progress_bar["value"] = percent
            self.value_label["text"] = f"{status} {percent}%"
        except Exception:
            pass

        self._mode = "determinate"
        self._status = status
        self._percent = percent
        self._last_draw = time.monotonic()
