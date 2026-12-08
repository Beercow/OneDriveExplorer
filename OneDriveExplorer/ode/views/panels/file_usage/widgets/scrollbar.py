"""Auto-hiding scrollbar used by File Usage headers."""

import tkinter as tk
from tkinter import ttk

class AutoScrollbar(ttk.Scrollbar):
    def __init__(self, master=None, **kwargs):
        super().__init__(master, **kwargs)
        self._geom_manager = None
        self._geom_options = {}

    def set(self, lo, hi):
        if float(lo) <= 0.0 and float(hi) >= 1.0:
            self._hide()
        else:
            self._show()
        super().set(lo, hi)

    def pack(self, **kwargs):
        self._geom_manager = "pack"
        self._geom_options = kwargs
        super().pack(**kwargs)

    def grid(self, **kwargs):
        self._geom_manager = "grid"
        self._geom_options = kwargs
        super().grid(**kwargs)

    def place(self, **kwargs):
        raise tk.TclError("AutoScrollbar does not support place()")

    def _hide(self):
        if self._geom_manager == "pack":
            super().pack_forget()
        elif self._geom_manager == "grid":
            super().grid_remove()

    def _show(self):
        if self._geom_manager == "pack":
            super().pack(**self._geom_options)
        elif self._geom_manager == "grid":
            super().grid(**self._geom_options)
