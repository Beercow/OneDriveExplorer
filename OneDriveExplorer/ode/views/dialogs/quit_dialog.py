import os
import sys
import tkinter as tk
from tkinter import ttk

import psutil
from ctypes import windll


GWL_STYLE = -16
WS_MAXIMIZEBOX = 0x00010000
WS_MINIMIZEBOX = 0x00020000


class QuitDialog:
    def __init__(self, root, application_path, sync_message=None):
        self.root = root
        self.application_path = application_path
        self.sync_message = sync_message
        self._syncing = False

        self.create_dialog()

    def create_dialog(self):
        self.win = tk.Toplevel(self.root)
        self.setup_window()
        self.create_widgets()

    def setup_window(self):
        self.win.title("Please confirm")
        self.win.wm_transient(self.root)

        icon_path = os.path.join(
            self.application_path,
            "Images",
            "titles",
            "favicon.ico"
        )

        if os.path.exists(icon_path):
            self.win.iconbitmap(icon_path)

        self.win.grab_set()
        self.win.focus_force()
        self.win.resizable(False, False)
        self.win.protocol("WM_DELETE_WINDOW", self.__callback)

        self.setup_window_style()

    def setup_window_style(self):
        hwnd = self.get_parent(self.win.winfo_id())

        old_style = self.get_window_long(hwnd, GWL_STYLE)

        new_style = (
            old_style
            & ~WS_MAXIMIZEBOX
            & ~WS_MINIMIZEBOX
        )

        self.set_window_long(hwnd, GWL_STYLE, new_style)

    @staticmethod
    def get_parent(hwnd):
        return windll.user32.GetParent(hwnd)

    @staticmethod
    def get_window_long(hwnd, index):
        return windll.user32.GetWindowLongW(hwnd, index)

    @staticmethod
    def set_window_long(hwnd, index, value):
        return windll.user32.SetWindowLongW(hwnd, index, value)

    def create_widgets(self):
        self.frame = ttk.Frame(
            self.win,
            relief="flat"
        )

        self.inner_frame = ttk.Frame(
            self.frame,
            relief="groove",
            padding=5
        )

        self.frame.grid(row=0, column=0)

        self.inner_frame.grid(
            row=0,
            column=0,
            padx=5,
            pady=5
        )

        self.label = ttk.Label(
            self.inner_frame,
            text="Are you sure you want to exit?",
            padding=5
        )

        self.yes = ttk.Button(
            self.inner_frame,
            text="Yes",
            takefocus=False,
            command=self.btn1
        )

        self.no = ttk.Button(
            self.inner_frame,
            text="No",
            takefocus=False,
            command=self.btn2
        )

        self.label.grid(
            row=0,
            column=0,
            columnspan=2
        )

        self.yes.grid(
            row=1,
            column=0,
            padx=5,
            pady=5
        )

        self.no.grid(
            row=1,
            column=1,
            padx=(0, 5),
            pady=5
        )

        self.sync_windows()

        self.root.bind(
            "<Configure>",
            self.sync_windows
        )

        self.win.bind(
            "<Configure>",
            self.sync_windows
        )

    def btn1(self):
        parent = psutil.Process(os.getpid())

        for child in parent.children(recursive=True):
            child.kill()

        self.cleanup_bindings()
        self.win.destroy()

        sys.exit()

    def btn2(self):
        self.cleanup_bindings()

        if self.sync_message:
            self.sync_message.bind_events()

        self.win.destroy()

    def cleanup_bindings(self):
        self.root.unbind("<Configure>")
        self.win.unbind("<Configure>")

    def __callback(self):
        return

    def sync_windows(self, event=None):
        if self._syncing:
            return

        try:
            self._syncing = True

            x = self.root.winfo_x()
            y = self.root.winfo_y()

            w = self.root.winfo_width()
            h = self.root.winfo_height()

            qw = self.win.winfo_width()
            qh = self.win.winfo_height()

            new_x = int(x + (w / 2) - (qw / 2))
            new_y = int(y + (h / 2) - (qh / 2))

            self.win.geometry(
                f"+{new_x}+{new_y}"
            )

        except Exception:
            pass

        finally:
            self._syncing = False
