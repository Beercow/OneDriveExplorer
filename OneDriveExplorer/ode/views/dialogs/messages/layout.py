"""MessageLayout behavior for the messages dialog."""

import tkinter as tk
from tkinter import ttk
class MessageLayoutMixin:
    def _theme_palette(self):
        style = ttk.Style(self.win)

        frame_bg = style.lookup("TFrame", "background") or self.win.cget("background")
        text_bg = (
            style.lookup("TEntry", "fieldbackground")
            or style.lookup("Treeview", "background")
            or frame_bg
        )
        text_fg = (
            style.lookup("TEntry", "foreground")
            or style.lookup("Treeview", "foreground")
            or "black"
        )
        select_bg = (
            style.lookup("Treeview", "background", state=["selected"])
            or style.lookup("TEntry", "selectbackground")
            or "#4a6984"
        )
        select_fg = (
            style.lookup("Treeview", "foreground", state=["selected"])
            or style.lookup("TEntry", "selectforeground")
            or "white"
        )
        border = (
            style.lookup("TEntry", "bordercolor")
            or style.lookup("TFrame", "bordercolor")
            or frame_bg
        )

        return {
            "frame_bg": frame_bg,
            "text_bg": text_bg,
            "text_fg": text_fg,
            "select_bg": select_bg,
            "select_fg": select_fg,
            "border": border,
        }

    def update_theme_colors(self, _event=None):
        """Apply the active ttk theme to the dialog's classic Tk widgets."""
        palette = self._theme_palette()

        try:
            self.win.configure(background=palette["frame_bg"])
        except tk.TclError:
            pass

        if hasattr(self, "tb"):
            try:
                self.tb.configure(
                    background=palette["text_bg"],
                    foreground=palette["text_fg"],
                    insertbackground=palette["text_fg"],
                    selectbackground=palette["select_bg"],
                    selectforeground=palette["select_fg"],
                    highlightbackground=palette["border"],
                    highlightcolor=palette["select_bg"],
                )
            except tk.TclError:
                pass

        return None

    def initialize_window(self):
        self.win = tk.Toplevel(self.root)
        self.win.title("Messages")
        self.win.wm_transient(self.root)
        self.win.iconbitmap(
            self.application_path + "/Images/titles/language_blue.ico"
        )
        self.win.minsize(400, 300)
        self.win.grab_set()
        self.win.focus_force()
        self.win.protocol("WM_DELETE_WINDOW", self.close_mess)

        self.message["background"] = ""
        self.message["foreground"] = ""

        self.frame = ttk.Frame(self.win)
        self.inner_frame = ttk.Frame(
            self.frame,
            relief="groove",
            padding=5,
        )

        self.create_widgets()
        self.win.bind(
            "<<ThemeChanged>>",
            self.update_theme_colors,
            add="+",
        )
        self.update_theme_colors()
        self.restore_tree_messages()

        self.sync_windows()

        self.root.bind("<Configure>", self.sync_windows)
        self.win.bind("<Configure>", self.sync_windows)

    def create_widgets(self):
        self.create_frames()
        self.create_treeview()
        self.create_textbox()
        self.create_labels_buttons()

        self.tree.bind(
            "<<TreeviewSelect>>",
            self.select,
        )

    def create_frames(self):
        self.frame.grid(
            row=0,
            column=0,
            sticky="nsew",
        )

        self.inner_frame.grid(
            row=0,
            column=0,
            padx=5,
            pady=5,
            sticky="nsew",
        )

        self.win.grid_rowconfigure(0, weight=1)
        self.win.grid_columnconfigure(0, weight=1)

        self.frame.grid_rowconfigure(0, weight=1)
        self.frame.grid_columnconfigure(0, weight=1)

        self.inner_frame.grid_rowconfigure(0, weight=1)
        self.inner_frame.grid_columnconfigure(0, weight=1)

    def create_treeview(self):
        self.columns = (
            "Message Date",
            "Message Type",
            "Message",
        )

        self.tree_scroll = ttk.Scrollbar(self.inner_frame)

        self.tree = ttk.Treeview(
            self.inner_frame,
            columns=self.columns,
            yscrollcommand=self.tree_scroll.set,
        )

        self.tree.heading(
            "Message Date",
            text="Message Date",
            anchor="w",
        )

        self.tree.heading(
            "Message Type",
            text="Message Type",
            anchor="w",
        )

        self.tree.heading(
            "Message",
            text="Message",
            anchor="w",
        )

        self.tree.column(
            "#0",
            minwidth=0,
            width=50,
            stretch=False,
            anchor="w",
        )

        self.tree.column(
            "Message Date",
            minwidth=0,
            width=150,
            stretch=False,
            anchor="w",
        )

        self.tree.column(
            "Message Type",
            minwidth=0,
            width=100,
            stretch=False,
            anchor="w",
        )

        self.tree_scroll.config(
            command=self.tree.yview,
        )

        self.tree.grid(
            row=0,
            column=0,
            columnspan=5,
            padx=(10, 0),
            pady=(10, 0),
            sticky="nsew",
        )

        self.tree_scroll.grid(
            row=0,
            column=5,
            padx=(0, 10),
            pady=(10, 0),
            sticky="nsew",
        )

    def create_textbox(self):
        self.tb_scroll = ttk.Scrollbar(self.inner_frame)

        self.tb = tk.Text(
            self.inner_frame,
            undo=False,
            height=10,
            width=87,
            yscrollcommand=self.tb_scroll.set,
        )

        self.tb_scroll.config(
            command=self.tb.yview,
        )

        self.tb.config(state="disabled")

        self.tb.grid(
            row=1,
            column=0,
            columnspan=5,
            padx=(10, 0),
            pady=(5, 10),
            sticky="nsew",
        )

        self.tb_scroll.grid(
            row=1,
            column=5,
            padx=(0, 10),
            pady=(5, 10),
            sticky="nsew",
        )

    def create_labels_buttons(self):
        self.total = ttk.Label(
            self.inner_frame,
            text="Total messages:",
        )

        self.value_label = ttk.Label(
            self.inner_frame,
            text="",
        )

        self.pb = ttk.Progressbar(
            self.inner_frame,
            orient="horizontal",
            length=160,
            mode="indeterminate",
        )

        self.clear = ttk.Button(
            self.inner_frame,
            text="Clear messages",
            takefocus=False,
            command=self.clear,
        )

        self.export = ttk.Button(
            self.inner_frame,
            text="Export messages",
            takefocus=False,
            command=self.export_message,
        )

        self.sg = ttk.Sizegrip(self.inner_frame)

        self.total.grid(
            row=2,
            column=0,
            padx=(10, 0),
            pady=(0, 5),
            sticky="w",
        )

        self.value_label.grid(
            row=2,
            column=1,
            padx=5,
            pady=(0, 5),
        )

        self.pb.grid(
            row=2,
            column=2,
            pady=(0, 5),
        )

        self.clear.grid(
            row=2,
            column=3,
            padx=5,
            pady=(0, 5),
            sticky="e",
        )

        self.export.grid(
            row=2,
            column=4,
            pady=(0, 5),
            sticky="e",
        )

        self.sg.grid(
            row=2,
            column=5,
            sticky="se",
        )

        self.pb.grid_remove()
