"""Synchronized progress window for OneDriveExplorer."""

import threading
import tkinter as tk
from tkinter import ttk

from ode.helpers.AnimatedGif import AnimatedGif


class SyncMessage:
    def __init__(self, root, *, application_path, style_provider, get_parent, get_window_long, set_window_long, gwl_style, ws_maximizebox, ws_minimizebox):
        self.application_path = application_path
        self.style_provider = style_provider
        self.get_parent = get_parent
        self.get_window_long = get_window_long
        self.set_window_long = set_window_long
        self.gwl_style = gwl_style
        self.ws_maximizebox = ws_maximizebox
        self.ws_minimizebox = ws_minimizebox
        self.root = root
        self.create_window()
        self.configure_window()
        self.create_widgets()
        self.bind_events()

    def create_window(self):
        self.win = tk.Toplevel(self.root)
        self.win.wm_transient(self.root)
        self.win.title("")
        self.win.iconbitmap(self.application_path + '/Images/titles/favicon.ico')
        self.win.focus_force()
        self.win.resizable(False, False)
        self.win.protocol("WM_DELETE_WINDOW", self.__callback)
        hwnd = self.get_parent(self.win.winfo_id())
        old_style = self.get_window_long(hwnd, self.gwl_style)
        new_style = old_style & ~self.ws_maximizebox & ~self.ws_minimizebox
        self.set_window_long(hwnd, self.gwl_style, new_style)
        self.win.overrideredirect(1)

    def configure_window(self):
        reg_font = ("Segoe UI", 14, "normal")
        bold_font = ("Segoe UI", 16, "bold")
        self.bgf = self.style_provider().lookup('Treeview', 'background')

        self.lbl_with_my_gif = AnimatedGif(self.win, self.application_path + '/Images/gui/load.gif', 0.1, self.bgf)
        self.label = ttk.Label(self.win, text="Please wait           ", font=bold_font, background=self.bgf)
        self.label1 = ttk.Label(self.win, text="Working...", font=reg_font, background=self.bgf)

    def create_widgets(self):
        self.lbl_with_my_gif.grid(row=0, column=0, rowspan=2)
        self.label.grid(row=0, column=1, sticky="nsew")
        self.label1.grid(row=1, column=1, sticky="nsew")
        self.lbl_with_my_gif.start()

    def bind_events(self):
        self.root.bind('<Configure>', self.sync_windows)
        self.win.bind('<Configure>', self.sync_windows)
        self.root.bind("<Map>", self.bring_window_back)

    def bring_window_back(self, e):
        self.win.attributes('-topmost', 1)
        self.win.attributes('-topmost', 0)

    def sync_windows(self, event=None):
        on_top = self.root.tk.eval('wm stackorder '+str(self.win)+' isabove '+str(self.root))
        if on_top == '0':
            self.bring_window_back(event)

        if 'thread_load' in str(threading.enumerate()) and len(threading.enumerate()) <= 4:
            self.root.unbind("<Configure>")
            self.root.unbind("<Map>")
            self.win.destroy()
        if len(threading.enumerate()) <= 3:
            self.root.unbind("<Configure>")
            self.root.unbind("<Map>")
            self.win.destroy()
        try:
            x = self.root.winfo_x()
            qw = self.win.winfo_width()
            y = self.root.winfo_y()
            qh = self.win.winfo_height()
            w = self.root.winfo_width()
            h = self.root.winfo_height()
            self.win.geometry("+%d+%d" % (x + w/2 - qw/2, y + h/2 - qh/2))
        except Exception:
            pass

    def close_sync(self):
        self.root.unbind("<Configure>")
        self.root.unbind("<Map>")
        self.win.destroy()

    def __callback(self):
        return

