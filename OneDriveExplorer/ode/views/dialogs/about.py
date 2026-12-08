import tkinter as tk
import webbrowser
from ctypes import windll

from tkinter import ttk


GWL_STYLE = -16
WS_MAXIMIZEBOX = 0x00010000
WS_MINIMIZEBOX = 0x00020000


def get_parent(hwnd):
    return windll.user32.GetParent(hwnd)


def get_window_long(hwnd, index):
    return windll.user32.GetWindowLongW(hwnd, index)


def set_window_long(hwnd, index, value):
    return windll.user32.SetWindowLongW(hwnd, index, value)


class About:
    def __init__(self, root, application_path, ode_img, version):
        self.root = root
        self.application_path = application_path
        self.ode_img = ode_img
        self.version = version
        self._release_link_visited = False

        self.create_window()
        self.configure_window()
        self.create_widgets()
        self.win.bind(
            "<<ThemeChanged>>",
            self.update_theme_colors,
            add="+",
        )
        self.update_theme_colors()

        self.sync_windows()

        self.root.bind("<Configure>", self.sync_windows)
        self.win.bind("<Configure>", self.sync_windows)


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

    def update_theme_colors(self, _event=None):
        """Apply the active ttk theme to classic Tk widgets in About."""
        palette = self._theme_palette()

        try:
            self.win.configure(background=palette["frame_bg"])
        except tk.TclError:
            pass

        if hasattr(self, "text"):
            try:
                self.text.configure(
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

        if hasattr(self, "label5"):
            dark = self._is_dark_color(palette["frame_bg"])
            if self._release_link_visited:
                link_color = "#D6A5FF" if dark else "#7A3E9D"
            else:
                link_color = "#66B3FF" if dark else "#0563C1"
            try:
                self.label5.configure(foreground=link_color)
            except tk.TclError:
                pass

        return None

    def create_window(self):
        self.win = tk.Toplevel(self.root)
        self.win.wm_transient(self.root)
        self.win.title("About OneDriveExplorer")
        self.win.iconbitmap(
            self.application_path + "/Images/titles/favicon.ico"
        )
        self.win.grab_set()
        self.win.focus_force()
        self.win.resizable(False, False)
        self.win.protocol("WM_DELETE_WINDOW", self.close_about)

    def configure_window(self):
        hwnd = get_parent(self.win.winfo_id())
        old_style = get_window_long(hwnd, GWL_STYLE)
        new_style = old_style & ~WS_MAXIMIZEBOX & ~WS_MINIMIZEBOX
        set_window_long(hwnd, GWL_STYLE, new_style)

    def create_widgets(self):
        self.frame = ttk.Frame(self.win)

        self.label = ttk.Label(
            self.frame,
            image=self.ode_img,
            anchor="n"
        )

        self.label1 = ttk.Label(
            self.frame,
            text="OneDriveExplorer",
            justify="left",
            anchor="w"
        )

        self.label2 = ttk.Label(
            self.frame,
            text=f"Version {self.version}",
            justify="left",
            anchor="w"
        )

        self.label3 = ttk.Label(
            self.frame,
            text=f"Copyright © {self.version[:4]}",
            justify="left",
            anchor="w"
        )

        self.label4 = ttk.Label(
            self.frame,
            text="Brian Maloney",
            justify="left",
            anchor="w"
        )

        self.label5 = ttk.Label(
            self.frame,
            text="L̲a̲t̲e̲s̲t̲_R̲e̲l̲e̲a̲s̲e̲",
            cursor="hand2",
            justify="left",
            anchor="w"
        )

        self.text = tk.Text(
            self.frame,
            width=27,
            height=8,
            wrap=tk.WORD
        )

        self.text.insert(
            tk.END,
            "GUI based application for reconstructing "
            "the folder structure of OneDrive"
        )

        self.text.config(state="disabled")

        self.scrollbv = ttk.Scrollbar(
            self.frame,
            orient="vertical",
            command=self.text.yview
        )

        self.text.configure(
            yscrollcommand=self.scrollbv.set
        )

        self.ok = ttk.Button(
            self.frame,
            text="OK",
            takefocus=False,
            command=self.close_about
        )

        self.bind_events()

        self.frame.grid(row=0, column=0)
        self.place_widgets()

    def bind_events(self):
        self.label5.bind(
            "<Double-Button-1>",
            self.callback
        )

    def place_widgets(self):
        self.label.grid(
            row=0,
            column=0,
            rowspan=6,
            padx=10,
            pady=(10, 0),
            sticky="n"
        )

        self.label1.grid(
            row=0,
            column=1,
            padx=(0, 10),
            pady=(10, 0),
            sticky="w"
        )

        self.label2.grid(
            row=1,
            column=1,
            sticky="w"
        )

        self.label3.grid(
            row=2,
            column=1,
            sticky="w"
        )

        self.label4.grid(
            row=3,
            column=1,
            sticky="w"
        )

        self.label5.grid(
            row=4,
            column=1,
            padx=(0, 10),
            pady=(0, 10),
            sticky="w"
        )

        self.text.grid(
            row=5,
            column=1,
            sticky="w"
        )

        self.scrollbv.grid(
            row=5,
            column=2,
            padx=(0, 10),
            sticky="nsew"
        )

        self.ok.grid(
            row=6,
            column=1,
            padx=(0, 10),
            pady=10,
            sticky="e"
        )

    def sync_windows(self, event=None):
        x = self.root.winfo_x()
        y = self.root.winfo_y()
        w = self.root.winfo_width()
        h = self.root.winfo_height()

        qw = self.win.winfo_width()
        qh = self.win.winfo_height()

        self.win.geometry(
            "+%d+%d"
            % (
                x + w / 2 - qw / 2,
                y + h / 2 - qh / 2
            )
        )

    def callback(self, event=None):
        webbrowser.open_new_tab(
            "https://github.com/Beercow/OneDriveExplorer/releases/latest"
        )
        self._release_link_visited = True
        self.update_theme_colors()

    def close_about(self):
        self.root.unbind("<Configure>")
        self.win.unbind("<Configure>")
        self.win.destroy()