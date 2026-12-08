# OneDriveExplorer - FileManager widget initialization
# Keeps widget construction separate from the FileManager coordinator.

import tkinter as tk
from tkinter import ttk


class FileManagerWidgets:
    def __init__(self, manager, parent, columns, menu_data):
        self.manager = manager
        self.parent = parent
        self.columns = columns
        self.menu_data = menu_data

    def initialize(self):
        # Populate the original FileManager attributes for compatibility.
        self_ref = self.manager
        # Boolean variables for checkbuttons
        self_ref.dateCreated = tk.BooleanVar(value=self.menu_data['Date_created'])
        self_ref.dateAccessed = tk.BooleanVar(value=self.menu_data['Date_accessed'])
        self_ref.dateModified = tk.BooleanVar(value=self.menu_data['Date_modified'])
        self_ref.size = tk.BooleanVar(value=self.menu_data['Size'])

        # Treeview for the current directory
        self_ref.tv2 = ttk.Treeview(self.parent, selectmode='browse', takefocus='false')

        # Treeview for the detailed information in a separate tab
        self_ref.tab2 = ttk.Frame(self.parent)
        self_ref.tv3 = ttk.Treeview(self_ref.tab2, columns=self.columns, selectmode='browse', takefocus='false')

        self_ref.fscrollbv = ttk.Scrollbar(self_ref.tab2, orient="vertical", command=self_ref.multiple_yview)
        self_ref.tv2.configure(yscrollcommand=self_ref.fscrollbv.set)
        self_ref.tv3.configure(yscrollcommand=self_ref.fscrollbv.set)

