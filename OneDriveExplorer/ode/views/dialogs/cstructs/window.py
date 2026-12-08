"""CStruct browser dialog."""

import tkinter as tk
from tkinter import ttk

from .data import CStructDataMixin
from .info import CStructInfoMixin
from .layout import CStructLayoutMixin
from .lifecycle import CStructLifecycleMixin


class CStructs(
    CStructLayoutMixin,
    CStructDataMixin,
    CStructInfoMixin,
    CStructLifecycleMixin,
):
    def __init__(self, root, df, application_path):
        self.root = root
        self.df = df
        self.application_path = application_path

        self.win = tk.Toplevel(self.root)
        self.setup_window()

        self.frame = ttk.Frame(self.win)

        self.inner_frame = ttk.Frame(
            self.frame,
            relief="groove",
        )

        self.cstruct_frame = ttk.Frame(
            self.inner_frame,
        )

        self.mid_frame = ttk.Frame(
            self.inner_frame,
        )
        self.mid_frame.columnconfigure(1, weight=1)

        self.bottom_frame = ttk.Frame(
            self.inner_frame,
        )
        self.bottom_frame.columnconfigure(4, weight=1)

        self.setup_cstruct_frame()
        self.setup_mid_frame()
        self.setup_bottom_frame()
        self.win.bind(
            "<<ThemeChanged>>",
            self.update_theme_colors,
            add="+",
        )
        self.update_theme_colors()

        if self.total["text"] == "0":
            self.disable_widgets()
        else:
            self.populate_plugin_list()
            self.sync_windows(self.win)
            self.grid_all_widgets()
            self.bind_events()
