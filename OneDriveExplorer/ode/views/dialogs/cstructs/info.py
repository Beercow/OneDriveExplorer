"""CStructInfo behavior for the CStruct browser."""

import tkinter as tk
import ctypes
from io import StringIO
from tkinter import ttk

from ruamel.yaml import YAML
from ode.views.components.regex_text import CustomText

set_window_pos = ctypes.windll.user32.SetWindowPos
set_window_long = ctypes.windll.user32.SetWindowLongPtrW
get_window_long = ctypes.windll.user32.GetWindowLongPtrW
get_parent = ctypes.windll.user32.GetParent

GWL_STYLE = -16
WS_MAXIMIZEBOX = 0x00010000
WS_MINIMIZEBOX = 0x00020000


class CStructInfoMixin:
    def more_info(self):
        self.info = tk.Toplevel(self.win)
        self.configure_info_window()

        self.info_frame = ttk.Frame(self.info)

        self.info_inner_frame = ttk.Frame(
            self.info_frame,
            padding=5,
            relief="groove",
        )

        self.scrollb = ttk.Scrollbar(
            self.info_inner_frame,
        )

        self.info_text = CustomText(
            self.info_inner_frame,
            yscrollcommand=self.scrollb.set,
            padx=5,
            pady=5,
        )

        self.scrollb.config(
            command=self.info_text.yview,
        )

        self.configure_info_text_tags()
        self.info.bind(
            "<<ThemeChanged>>",
            self.update_theme_colors,
            add="+",
        )
        self.update_theme_colors()

        yaml = YAML()
        yaml.compact(
            seq_seq=False,
            seq_map=False,
        )

        for i in self.plugin_list.curselection():
            record = self._selected_record(i)
            if record is None:
                continue

            string_stream = StringIO()
            yaml.dump(
                self._record_functions(record),
                string_stream,
            )

            self.info_text.insert(
                "end",
                string_stream.getvalue(),
            )

            self.highlight_patterns_in_info_text()

        self.grid_info_widgets()
        self.sync_windows(self.info)

        self.info_text.bind(
            "<Key>",
            lambda event: "break",
        )

        self.info_text.bind(
            "<Button>",
            lambda event: "break",
        )

        self.info_text.bind(
            "<Motion>",
            lambda event: "break",
        )

    def configure_info_window(self):
        self.info.title(
            self.plugin_list.get(
                self.plugin_list.curselection()[0]
            )
        )

        self.info.iconbitmap(
            self.application_path
            + "/Images/titles/window_info.ico"
        )

        self.info.grab_set()
        self.info.focus_force()
        self.info.resizable(False, False)

        hwnd = get_parent(self.info.winfo_id())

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

    def _is_dark_color(self, color):
        try:
            red, green, blue = self.win.winfo_rgb(color)
        except tk.TclError:
            return False

        luminance = (
            0.2126 * red
            + 0.7152 * green
            + 0.0722 * blue
        ) / 65535.0
        return luminance < 0.5

    def _apply_info_theme(self, palette):
        if not hasattr(self, "info_text"):
            return

        try:
            if not self.info_text.winfo_exists():
                return
        except tk.TclError:
            return

        try:
            self.info.configure(background=palette["frame_bg"])
        except tk.TclError:
            pass

        self.info_text.configure(
            background=palette["tree_bg"],
            foreground=palette["tree_fg"],
            insertbackground=palette["tree_fg"],
            selectbackground=palette["select_bg"],
            selectforeground=palette["select_fg"],
            highlightbackground=palette["border"],
            highlightcolor=palette["select_bg"],
        )
        self.configure_info_text_tags(palette)

    def configure_info_text_tags(self, palette=None):
        if palette is None:
            palette = self._theme_palette()

        dark = self._is_dark_color(palette["tree_bg"])
        if dark:
            colors = {
                "blue": "#6EA8FE",
                "black": palette["tree_fg"],
                "green": "#75D18A",
                "gray": "#A7ADB7",
                "dblue": "#7CC7FF",
                "black2": palette["tree_fg"],
                "dgreen": "#9AD17B",
            }
        else:
            colors = {
                "blue": "#005FB8",
                "black": palette["tree_fg"],
                "green": "#2E7D32",
                "gray": "#666666",
                "dblue": "#0067C0",
                "black2": palette["tree_fg"],
                "dgreen": "#4F772D",
            }

        for tag, color in colors.items():
            self.info_text.tag_configure(
                tag,
                foreground=color,
            )

    def highlight_patterns_in_info_text(self):
        self.info_text.highlight_pattern(
            "Function|Description|Event_ID|EventId|Provider_GUID|Flags|Structure(?=:)",
            "blue",
            regexp=True,
        )

        self.info_text.highlight_pattern(
            r":\s|:\s\||\s.*?(?=;)",
            "black",
            regexp=True,
        )

        self.info_text.highlight_pattern(
            r"#\s.*?$",
            "green",
            regexp=True,
        )

        self.info_text.highlight_pattern(
            r"#define\s.*?$|{|}|;|(\];)|(?:\S)(\[)",
            "gray",
            regexp=True,
        )

        self.info_text.highlight_pattern(
            r"(?:\S)(?=\[)",
            "black2",
            regexp=True,
        )

        self.info_text.highlight_pattern(
            r"//.*?$",
            "dgreen",
            regexp=True,
        )

        self.info_text.highlight_pattern(
            r"\s(BYTE|CHAR|DWORD|INT|INT128|INT16|INT32|INT64|INT8|"
            r"LONG|LONG32|LONG64|LONGLONG|OWORD|QWORD|SHORT|UCHAR|"
            r"UINT|UINT128|UINT16|UINT32|UINT64|UINT8|ULONG|ULONG64|"
            r"ULONGLONG|USHORT|WCHAR|WORD|__int128|__int16|__int32|"
            r"__int64|__int8|char|int|int128|int128_t|int16|int16_t|"
            r"int32|int32_t|int64|int64_t|int8|int8_t|long long|long|"
            r"short|signed char|signed int|signed long long|signed long|"
            r"signed short|struct|u1|u16|u2|u4|u8|uchar|uint|uint128|"
            r"uint128_t|uint16|uint16_t|uint32|uint32_t|uint64|uint64_t|"
            r"uint8|uint8_t|ulong|unsigned __int128|unsigned char|"
            r"unsigned int|unsigned long long|unsigned long|"
            r"unsigned short|ushort|void|wchar|wchar_t)\s",
            "dblue",
            regexp=True,
        )

    def grid_info_widgets(self):
        self.info_frame.grid(
            row=0,
            column=0,
        )

        self.info_inner_frame.grid(
            row=0,
            column=0,
            padx=5,
            pady=5,
        )

        self.info_text.grid(
            row=0,
            column=0,
            padx=(5, 0),
            pady=5,
        )

        self.scrollb.grid(
            row=0,
            column=1,
            padx=(0, 5),
            pady=5,
            sticky="nsew",
        )
