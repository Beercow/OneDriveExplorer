"""CStructLayout behavior for the CStruct browser."""

import tkinter as tk
import ctypes
from tkinter import ttk


set_window_long = ctypes.windll.user32.SetWindowLongPtrW
get_window_long = ctypes.windll.user32.GetWindowLongPtrW
get_parent = ctypes.windll.user32.GetParent

GWL_STYLE = -16
WS_MAXIMIZEBOX = 0x00010000
WS_MINIMIZEBOX = 0x00020000


class CStructLayoutMixin:
    def setup_window(self):
        self.win.title("CStructs")
        self.win.wm_transient(self.root)

        self.win.iconbitmap(
            self.application_path
            + "/Images/titles/cstruct.ico"
        )

        self.win.grab_set()
        self.win.focus_force()
        self.win.resizable(False, False)

        self.win.protocol(
            "WM_DELETE_WINDOW",
            self.close_plugins,
        )

        hwnd = get_parent(self.win.winfo_id())

        old_style = get_window_long(
            hwnd,
            GWL_STYLE,
        )

        new_style = (
            old_style
            & ~WS_MAXIMIZEBOX
            & ~WS_MINIMIZEBOX
        )

        set_window_long(
            hwnd,
            GWL_STYLE,
            new_style,
        )


    def _theme_palette(self):
        style = ttk.Style(self.win)

        frame_bg = style.lookup("TFrame", "background") or self.win.cget("background")
        tree_bg = style.lookup("Treeview", "background") or frame_bg
        tree_fg = style.lookup("Treeview", "foreground") or "black"
        entry_bg = style.lookup("TEntry", "fieldbackground") or tree_bg
        entry_fg = style.lookup("TEntry", "foreground") or tree_fg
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
            "tree_bg": tree_bg,
            "tree_fg": tree_fg,
            "entry_bg": entry_bg,
            "entry_fg": entry_fg,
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

        for widget in (self.plugin_list, self.function_list):
            widget.configure(
                background=palette["tree_bg"],
                foreground=palette["tree_fg"],
                selectbackground=palette["select_bg"],
                selectforeground=palette["select_fg"],
                highlightbackground=palette["border"],
                highlightcolor=palette["select_bg"],
            )

        for widget in (
            self.entry1,
            self.entry2,
            self.entry3,
            self.entry4,
            self.entry5,
        ):
            widget.configure(
                background=palette["entry_bg"],
                foreground=palette["entry_fg"],
                insertbackground=palette["entry_fg"],
                selectbackground=palette["select_bg"],
                selectforeground=palette["select_fg"],
                highlightbackground=palette["border"],
                highlightcolor=palette["select_bg"],
            )

        if hasattr(self, "_apply_info_theme"):
            self._apply_info_theme(palette)

        return None

    def setup_cstruct_frame(self):
        self.plugin_list = tk.Listbox(
            self.cstruct_frame,
            activestyle="dotbox",
            exportselection=False,
            width=70,
            bd=0,
            font="TkDefaultFont",
        )

        self.scrollbv = ttk.Scrollbar(
            self.cstruct_frame,
            orient="vertical",
            command=self.plugin_list.yview,
        )

        self.plugin_list.configure(
            yscrollcommand=self.scrollbv.set,
        )

    def setup_mid_frame(self):
        self.code_label = ttk.Label(
            self.mid_frame,
            text="Code file",
            justify="left",
            anchor="w",
        )

        self.entry1 = tk.Text(
            self.mid_frame,
            exportselection=False,
            font="TkDefaultFont",
            cursor="arrow",
            width=49,
            height=1,
            padx=5,
        )

        self.author_label = ttk.Label(
            self.mid_frame,
            text="Author",
            justify="left",
            anchor="w",
        )

        self.entry2 = tk.Text(
            self.mid_frame,
            exportselection=False,
            font="TkDefaultFont",
            cursor="arrow",
            width=49,
            height=1,
            padx=5,
        )

        self.function_label = ttk.Label(
            self.mid_frame,
            text="Functions",
            justify="left",
            anchor="w",
        )

        self.function_list = tk.Listbox(
            self.mid_frame,
            activestyle="none",
            font="TkDefaultFont",
            exportselection=False,
            width=48,
            relief="flat",
            height=5,
            bd=1,
            selectmode="SINGLE",
        )

        self.fscrollbv = ttk.Scrollbar(
            self.mid_frame,
            orient="vertical",
            command=self.function_list.yview,
        )

        self.function_list.configure(
            yscrollcommand=self.fscrollbv.set,
        )

        self.version_label = ttk.Label(
            self.mid_frame,
            text="Version",
            justify="left",
            anchor="w",
        )

        self.entry3 = tk.Text(
            self.mid_frame,
            exportselection=False,
            font="TkDefaultFont",
            cursor="arrow",
            width=49,
            height=1,
            padx=5,
        )

        self.id_label = ttk.Label(
            self.mid_frame,
            text="Internal GUID",
            justify="left",
            anchor="w",
        )

        self.entry4 = tk.Text(
            self.mid_frame,
            exportselection=False,
            font="TkDefaultFont",
            cursor="arrow",
            width=49,
            height=1,
            padx=5,
        )

        self.description_label = ttk.Label(
            self.mid_frame,
            text="Description",
            justify="left",
            anchor="w",
        )

        self.entry5 = tk.Text(
            self.mid_frame,
            exportselection=False,
            font="TkDefaultFont",
            cursor="arrow",
            width=49,
            height=1,
            padx=5,
        )

    def setup_bottom_frame(self):
        self.load_label = ttk.Label(
            self.bottom_frame,
            text="CStructs loaded:",
            justify="left",
            anchor="w",
        )

        self.sl = ttk.Separator(
            self.bottom_frame,
            orient="vertical",
        )

        self.total = ttk.Label(
            self.bottom_frame,
            text=f"{self.df.shape[0]}",
            anchor="center",
            width=3,
        )

        self.sr = ttk.Separator(
            self.bottom_frame,
            orient="vertical",
        )

        self.btn = ttk.Button(
            self.bottom_frame,
            text="Add'l. Info",
            takefocus=False,
            command=self.more_info,
        )

    def grid_all_widgets(self):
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

        self.cstruct_frame.grid(
            row=0,
            column=0,
            padx=10,
            pady=(10, 5),
            sticky="nsew",
        )

        self.mid_frame.grid(
            row=1,
            column=0,
            padx=10,
            pady=5,
            sticky="nsew",
        )

        self.bottom_frame.grid(
            row=2,
            column=0,
            padx=10,
            pady=(5, 4),
            sticky="nsew",
        )

        self.plugin_list.grid(
            row=0,
            column=0,
            sticky="nsew",
        )

        self.scrollbv.grid(
            row=0,
            column=1,
            sticky="nsew",
        )

        self.code_label.grid(
            row=0,
            column=0,
            pady=(0, 5),
            sticky="w",
        )

        self.entry1.grid(
            row=0,
            column=1,
            columnspan=2,
            pady=(0, 5),
            sticky="e",
        )

        self.author_label.grid(
            row=2,
            column=0,
            pady=(0, 5),
            sticky="w",
        )

        self.entry2.grid(
            row=2,
            column=1,
            columnspan=2,
            pady=(0, 5),
            sticky="e",
        )

        self.function_label.grid(
            row=3,
            column=0,
            pady=(0, 5),
            sticky="nw",
        )

        self.function_list.grid(
            row=3,
            column=1,
            pady=(0, 5),
            sticky="e",
        )

        self.fscrollbv.grid(
            row=3,
            column=2,
            pady=(0, 5),
            sticky="nsew",
        )

        self.version_label.grid(
            row=4,
            column=0,
            pady=(0, 5),
            sticky="w",
        )

        self.entry3.grid(
            row=4,
            column=1,
            columnspan=2,
            pady=(0, 5),
            sticky="e",
        )

        self.id_label.grid(
            row=5,
            column=0,
            pady=(0, 5),
            sticky="w",
        )

        self.entry4.grid(
            row=5,
            column=1,
            columnspan=2,
            pady=(0, 5),
            sticky="e",
        )

        self.description_label.grid(
            row=6,
            column=0,
            pady=(0, 5),
            sticky="w",
        )

        self.entry5.grid(
            row=6,
            column=1,
            columnspan=2,
            pady=(0, 5),
            sticky="e",
        )

        self.load_label.grid(
            row=0,
            column=0,
            padx=(0, 5),
            sticky="w",
        )

        self.sl.grid(
            row=0,
            column=1,
            sticky="nsw",
        )

        self.total.grid(
            row=0,
            column=2,
            sticky="w",
        )

        self.sr.grid(
            row=0,
            column=3,
            sticky="nsw",
        )

        self.btn.grid(
            row=0,
            column=4,
            pady=(0, 5),
            sticky="e",
        )

    def bind_events(self):
        self.plugin_list.bind(
            "<<ListboxSelect>>",
            self.selected_item,
        )

        self.function_list.bind(
            "<Button>",
            lambda event: "break",
        )

        self.function_list.bind(
            "<Motion>",
            lambda event: "break",
        )

        for entry in (
            self.entry1,
            self.entry2,
            self.entry3,
            self.entry4,
            self.entry5,
        ):
            entry.bind(
                "<Button-1>",
                lambda event: "break",
            )

        self.root.bind(
            "<Configure>",
            self.sync_windows,
        )

        self.win.bind(
            "<Configure>",
            self.sync_windows,
        )
