"""Treeview column header widget."""

import tkinter as tk
from tkinter import ttk


class TreeviewHeaderWidget(ttk.Frame):
    def __init__(self, master=None, columns=None, **kwargs):
        super().__init__(master, **kwargs)

        # Create TreeView widget
        self.treeview = ttk.Treeview(self, columns=columns, show="headings")

        # Add headers to the TreeView
        for col in columns:
            self.treeview.heading(col, text=col, anchor="w")

        # Set the height of the treeview to 0 to hide rows
        self.treeview["height"] = 0

        # Pack the TreeView inside the custom widget
        self.treeview.pack(fill=tk.BOTH, expand=True)
