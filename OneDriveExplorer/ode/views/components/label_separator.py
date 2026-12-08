"""Label separator widget with explicit theme and font dependencies."""

import tkinter as tk
from tkinter import ttk


class LabelSeparator(tk.Frame):
    def __init__(self, parent, text="", width="", *args, style, font_provider):
        self._style = style
        self._font_provider = font_provider
        tk.Frame.__init__(self, parent, *args)

        self.bgf = self._style.lookup('Treeview', 'background')

        self.configure(background=self.bgf)
        self.grid_columnconfigure(0, weight=1)

        self.separator = ttk.Separator(self, orient=tk.HORIZONTAL)
        self.separator.grid(row=0, column=0, sticky="ew")

        self.label = ttk.Label(self, text=text, font=self._font_provider(), background=self.bgf)
        self.label.grid(row=0, column=0, padx=width, sticky="w")

    def update_font(self):
        self.label.config(font=self._font_provider())

    def update_theme(self):
        new_bgf = self._style.lookup('Treeview', 'background')
        new_fgf = self._style.lookup('Treeview', 'foreground') or 'black'
        self.configure(background=new_bgf)
        self.label.configure(background=new_bgf, foreground=new_fgf)


