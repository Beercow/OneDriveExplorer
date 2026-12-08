"""Treeview event handling for OneDriveExplorer."""

import re
import tkinter as tk
from tkinter import ttk


class TreeviewEvents:
    """Handle the paired file Treeviews without owning their data."""

    def __init__(self, manager, popup_manager, file_items, panes, clear_search):
        self.manager = manager
        self.popup_manager = popup_manager
        self.file_items = file_items
        self.panes = panes
        self.clear_search = clear_search

    def __getattr__(self, name):
        return getattr(self.manager, name)

    def configure_bindings(self):
        for tv in [self.tv2, self.tv3]:
            tv.bind('<<TreeviewSelect>>', self.multiple_select)
            # A single dispatcher owns right-click handling.  Previously the
            # popup binding was immediately replaced by the column-header
            # binding below because tkinter ``bind`` replaces an existing
            # callback unless ``add`` is requested.
            tv.bind("<Button-3>", self.on_click)
            tv.bind('<MouseWheel>', self.multiple_yview_scroll)

        self.tv2.bind('<Button-1>', self.handle_click)
        self.tv2.bind('<Motion>', self.handle_click)
        self.tv2.bind('<Double-Button-1>', self.handle_double_click)
        self.tv3.bind('<Double-Button-1>', self.handle_double_click)


    def on_click(self, event):
        """Dispatch a right-click based on the region actually clicked.

        Column headings keep ODE's column chooser.  File/folder rows use the
        normal PopupManager context menu.  Using ``event.widget`` is important
        because the paired middle-pane Treeviews share this handler.
        """
        widget = event.widget
        region = widget.identify_region(event.x, event.y)

        if region not in {"heading", "separator"}:
            if region in {"tree", "cell"}:
                self.popup_manager.do_popup(event)
            return "break"

        # Create a Toplevel window to act as the column chooser.
        headerMenu = tk.Toplevel(self.parent)
        headerMenu.wm_overrideredirect(True)
        headerMenu.geometry(f"+{event.x_root}+{event.y_root}")

        headerFrame = ttk.Frame(headerMenu, borderwidth=2, relief="solid")
        headerFrame.pack()

        ttk.Label(headerFrame, text="Select Columns").pack(padx=10, pady=(10, 0))
        ttk.Checkbutton(headerFrame, text="Date created", variable=self.dateCreated).pack(anchor='w', padx=10, pady=(10, 0))
        ttk.Checkbutton(headerFrame, text="Date accessed", variable=self.dateAccessed).pack(anchor='w', padx=10)
        ttk.Checkbutton(headerFrame, text="Date modified", variable=self.dateModified).pack(anchor='w', padx=10)
        ttk.Checkbutton(headerFrame, text="Size", variable=self.size).pack(anchor='w', padx=10, pady=(0, 10))

        def close_menu(_event):
            self.configure_columns()
            if headerMenu.winfo_exists():
                headerMenu.destroy()

        headerFrame.bind("<FocusOut>", close_menu)
        headerMenu.focus_set()
        return "break"


    def sort_treeviews_mixed(self, tree1, tree2, col, descending):
        # Sort tree1 by the tag first and then the specified column
        if col == '#0':  # If sorting by the tree's label column
            data = [(tree1.item(item, 'text'), item) for item in tree1.get_children('')]
        else:
            data = [(tree1.set(item, col), item) for item in tree1.get_children('')]

        # Get the tags for each item
        data_with_tags = [(self.tv3.item(item, 'tags')[0], row, item) for row, item in data]

        # Sort first by tag and then by the selected column
        if col == 'Size':
            sorted_data = sorted(data_with_tags, key=lambda x: (int(x[0]), self.extract_number(x[1])), reverse=descending)
        else:
            sorted_data = sorted(data_with_tags, key=lambda x: (x[0], x[1].lower()), reverse=descending)

        # Apply the sorted order to tree1 and tree2
        for index, (tags, val, item) in enumerate(sorted_data):
            tree1.move(item, '', index)
            tree2.move(item, '', index)

        # Reverse sort next time for both treeviews
        try:
            tree1.heading(col, command=lambda: self.sort_treeviews_mixed(tree1, tree2, col, not descending))
            tree2.heading(col, command=lambda: self.sort_treeviews_mixed(tree1, tree2, col, not descending))
        except Exception:
            pass


    def extract_number(self, s):
        match = re.search(r'\d+', s.replace(',', ''))
        return int(match.group()) if match else 0


    def handle_click(self, event):
        if self.tv2.identify_region(event.x, event.y) == "separator":
            return "break"


    def handle_double_click(self, event):
        # Navigation must never wait for ODL correlation.  Mark any pending
        # result stale before changing the tree selection; the background
        # worker may finish naturally, but it can no longer overwrite the
        # Log Entries pane for the item we are leaving.
        try:
            self.manager.log_correlation.cancel_pending(clear=True)
        except Exception:
            pass

        cur_item = event.widget.selection()
        values = list(event.widget.item(cur_item, 'values'))

        def handle_folder():
            parent = self.tv.parent(cur_item[0])
            self.tv.selection_set(cur_item[0])
            item_id = cur_item[0]

            return parent, item_id

        if not any(('folderStatus:' in item or 'webURL:' in item) for item in values):
            try:
                if values[2] == '':
                    parent, item_id = handle_folder()   # ← jump here directly
                    return
                if len(self.panes.panes()) == 3:
                    for key, val in self.file_items.items():
                        if cur_item[0] in val:
                            self.file = cur_item[0]
                            parent = self.tv.parent(key)
                            self.tv.selection_set(key)
                            item_id = key
                else:
                    return
            except Exception:
                return
        else:
            parent, item_id = handle_folder()

        while True:
            if item_id:
                parent = self.tv.parent(item_id)
            if parent:
                self.tv.item(parent, open=True)
                item_id = parent
            else:
                break

        self.clear_search()


    def multiple_yview(self, *args):
        self.tv2.yview(*args)
        self.tv3.yview(*args)


    def multiple_yview_scroll(self, event):
        if str(event.widget) == '.!frame.!frame.!myscrollablenotebook.!frame2.!panedwindow.!frame3.!treeview':
            self.tv2.yview_scroll(-1 * int(event.delta / 120), "units")
        elif str(event.widget) == '.!frame.!frame.!myscrollablenotebook.!frame2.!panedwindow.!treeview':
            self.tv3.yview_scroll(-1 * int(event.delta / 120), "units")


    def multiple_select(self, event):
        try:
            if str(event.widget) == '.!frame.!frame.!myscrollablenotebook.!frame2.!panedwindow.!treeview':
                cur_item = self.tv2.selection()
                cur_item2 = self.tv3.selection()
                if not cur_item2:
                    cur_item2 = ('0',)
                if cur_item[0] != cur_item2[0]:
                    self.tv3.selection_set(cur_item[0])

            elif str(event.widget) == '.!frame.!frame.!myscrollablenotebook.!frame2.!panedwindow.!frame3.!treeview':
                cur_item = self.tv3.selection()
                cur_item2 = self.tv2.selection()
                if not cur_item2:
                    cur_item2 = ('0',)
                if cur_item[0] != cur_item2[0]:
                    self.tv2.selection_set(cur_item[0])
                self.new_selection(event)

        except Exception:
            pass


