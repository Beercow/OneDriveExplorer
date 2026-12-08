"""Animated GIF label for Tkinter without blocking the Tk event loop.

The GIF frames are decoded once when the widget is created.  Animation then
only swaps already-created ``PhotoImage`` instances, which keeps the UI much
more responsive than reopening the GIF file for every frame.
"""
from __future__ import annotations

import tkinter as tk


class AnimatedGif(tk.Label):
    """Display an animated GIF using Tk ``after`` callbacks.

    ``start()`` and ``stop()`` are restart-safe.  ``subsample`` can be used to
    render a smaller copy of the same GIF (for example ``4`` turns a 64x64 GIF
    into a 16x16 toolbar indicator).
    """

    def __init__(self, root, gif_file, delay=0.04, bg="", *, subsample=1):
        super().__init__(
            root,
            borderwidth=0,
            highlightthickness=0,
            background=bg or None,
        )
        self.root = root
        self.gif_file = gif_file
        self.delay = max(0.01, float(delay))
        self.subsample = max(1, int(subsample))

        self._frames: list[tk.PhotoImage] = []
        self._frame_index = 0
        self._after_id = None
        self._running = False
        self._load_frames()

        if self._frames:
            self.configure(image=self._frames[0])

    def _load_frames(self):
        index = 0
        while True:
            try:
                frame = tk.PhotoImage(
                    file=self.gif_file,
                    format=f"gif -index {index}",
                )
            except tk.TclError:
                break

            if self.subsample > 1:
                frame = frame.subsample(self.subsample, self.subsample)
            self._frames.append(frame)
            index += 1

        # A malformed/unsupported image should not turn a busy indicator into
        # an application-startup failure.  Leave the label empty instead.
        if not self._frames:
            try:
                frame = tk.PhotoImage(file=self.gif_file)
                if self.subsample > 1:
                    frame = frame.subsample(self.subsample, self.subsample)
                self._frames.append(frame)
            except tk.TclError:
                pass

    def start(self):
        """Start or resume the animation."""
        if self._running or not self._frames:
            return
        self._running = True
        self._show_next_frame()

    def stop(self):
        """Stop the animation and cancel its pending Tk callback."""
        self._running = False
        if self._after_id is not None:
            try:
                self.after_cancel(self._after_id)
            except (tk.TclError, ValueError):
                pass
            self._after_id = None

    def _show_next_frame(self):
        if not self._running or not self.winfo_exists() or not self._frames:
            self._after_id = None
            return

        self.configure(image=self._frames[self._frame_index])
        self._frame_index = (self._frame_index + 1) % len(self._frames)
        try:
            self._after_id = self.after(
                max(1, int(self.delay * 1000)),
                self._show_next_frame,
            )
        except tk.TclError:
            self._after_id = None
            self._running = False

    def destroy(self):
        self.stop()
        super().destroy()

    # Compatibility with the old helper.  Tk widgets must only be updated on
    # the Tk thread, so these intentionally use the normal after-based loop.
    def start_thread(self):
        self.start()

    def stop_thread(self):
        self.stop()
