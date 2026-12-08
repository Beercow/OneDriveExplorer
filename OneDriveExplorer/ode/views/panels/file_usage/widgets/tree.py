"""Nested Treeview widget used in the File Usage details pane."""

import tkinter as tk
from tkinter import ttk, font

from .scrollbar import AutoScrollbar
class TreeViewWidget(ttk.Frame):
    def __init__(self, parent, excluded_columns=None, *args, **kwargs):
        super().__init__(parent, *args, **kwargs)
        self.excluded_columns = set(excluded_columns) if excluded_columns else set()
        self.style = ttk.Style()
        self._raw_values = {}

        # Frame to hold the treeview and scrollbars
        container = ttk.Frame(self)
        container.pack(fill="both", expand=True)

        container.grid_rowconfigure(0, weight=1)
        container.grid_columnconfigure(0, weight=1)

        # Create scrollbars
        self.v_scrollbar = AutoScrollbar(container, orient="vertical")
        self.h_scrollbar = AutoScrollbar(container, orient="horizontal")

        # TreeView Widget
        self.tree = ttk.Treeview(
            container,
            columns=("Value",),
            show="tree",
            style="File.Treeview",
            yscrollcommand=self.v_scrollbar.set,
            xscrollcommand=self.h_scrollbar.set
        )
        self.tree.heading("#0", text="Column Name", anchor="w")
        self.tree.heading("Value", text="Value", anchor="w")
        self.tree.column("#0", anchor="w", width=370, stretch=False)
        self.tree.column("Value", anchor="w", width=250, stretch=False)

        # Link scrollbars to treeview
        self.v_scrollbar.config(command=self.tree.yview)
        self.h_scrollbar.config(command=self.tree.xview)

        # Layout
        self.tree.grid(row=0, column=0, sticky="nsew")
        self.v_scrollbar.grid(row=0, column=1, sticky="ns")
        self.h_scrollbar.grid(row=1, column=0, sticky="ew")

        self._apply_treeview_style()
        self.tree.bind("<Double-1>", self._open_selected_value, add="+")

    def _apply_treeview_style(self):
        bg = self.style.lookup('TLabel', 'background')
        fg = self.style.lookup('TLabel', 'foreground') or 'black'

        self.style.configure("File.Treeview",
                             background=bg,
                             foreground=fg,
                             fieldbackground=bg)

        self.tree.tag_configure("highlight", background=bg, foreground=fg)

    def adjust_column_widths(self):
        style = ttk.Style()
        treeview_font = font.nametofont(style.lookup("Treeview", "font"))
        for col in self.tree["columns"]:
            max_width = treeview_font.measure(col)

            def recurse_items(item=""):
                nonlocal max_width
                for child in self.tree.get_children(item):
                    value = self.tree.set(child, col)
                    max_width = max(max_width, treeview_font.measure(value))
                    recurse_items(child)

            recurse_items()
            self.tree.column(col, width=max_width + 10)

    @staticmethod
    def _single_line_preview(value):
        """Return a lossless one-line Treeview preview for scalar values.

        ttk.Treeview rows have a fixed height, so embedded newlines are clipped.
        Replacing line breaks with a visible marker keeps every line available
        in the row while the original value is retained for the full-value
        viewer.
        """
        if value is None:
            return ""
        text = str(value)
        return text.replace("\r\n", " ↵ ").replace("\r", " ↵ ").replace("\n", " ↵ ")

    def set_data(self, row_data):
        """Update the tree with new data from a single row."""
        self.tree.delete(*self.tree.get_children())  # Clear existing data
        self._raw_values.clear()
        nested_data = self.build_nested_dict(row_data)
        root_node = self.tree.insert("", "end", text="Root", values=(""), tags=("highlight",))  # Root placeholder
        self.insert_tree(root_node, nested_data)
        self.adjust_column_widths()

    def build_nested_dict(self, row):
        """Convert a flat row dictionary to a nested dictionary while excluding certain columns."""
        nested = {}
        for key, value in row.items():
            if key in self.excluded_columns:
                continue

            parts = key.split(".")
            d = nested
            for part in parts[:-1]:
                d = d.setdefault(part, {})
            d[parts[-1]] = value
        return nested

    def insert_tree(self, parent, data, path=()):
        """Recursively insert dictionary data into the TreeView."""
        for key, value in data.items():
            current_path = path + (str(key),)
            if isinstance(value, dict):
                node = self.tree.insert(parent, "end", text=key, values=(""), tags=("highlight",))  # Category node
                self.insert_tree(node, value, current_path)  # Recursively insert sub-levels
            else:
                preview = self._single_line_preview(value)
                node = self.tree.insert(parent, "end", text=key, values=(preview,), tags=("highlight",))  # Leaf node
                self._raw_values[node] = (".".join(current_path), "" if value is None else str(value))


    def _theme_palette(self):
        style = ttk.Style(self)
        tree_bg = style.lookup("Treeview", "fieldbackground") or style.lookup("Treeview", "background")
        tree_fg = style.lookup("Treeview", "foreground") or style.lookup("TLabel", "foreground") or "black"
        frame_bg = style.lookup("TFrame", "background") or tree_bg or "white"
        entry_bg = style.lookup("TEntry", "fieldbackground") or tree_bg or frame_bg
        select_bg = (
            style.lookup("Treeview", "selectbackground", ("selected",))
            or style.lookup("TEntry", "selectbackground")
            or "#0078d7"
        )
        select_fg = (
            style.lookup("Treeview", "selectforeground", ("selected",))
            or style.lookup("TEntry", "selectforeground")
            or tree_fg
        )
        border = style.lookup("TEntry", "bordercolor") or style.lookup("TFrame", "background") or frame_bg
        return {
            "frame_bg": frame_bg,
            "text_bg": entry_bg,
            "text_fg": tree_fg,
            "select_bg": select_bg,
            "select_fg": select_fg,
            "border": border,
        }

    def _open_selected_value(self, event):
        """Open the complete original value for a double-clicked leaf row."""
        item = self.tree.identify_row(event.y)
        if not item or item not in self._raw_values:
            return

        field_name, raw_value = self._raw_values[item]
        if not raw_value:
            return

        viewer = tk.Toplevel(self)
        viewer.title(f"FileUsageSync value - {field_name}")
        viewer.geometry("900x500")
        viewer.minsize(600, 300)

        outer = ttk.Frame(viewer, padding=8)
        outer.pack(fill="both", expand=True)
        ttk.Label(outer, text=field_name).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 6))

        text_widget = tk.Text(outer, wrap="none", undo=False)
        yscroll = ttk.Scrollbar(outer, orient="vertical", command=text_widget.yview)
        xscroll = ttk.Scrollbar(outer, orient="horizontal", command=text_widget.xview)
        text_widget.configure(yscrollcommand=yscroll.set, xscrollcommand=xscroll.set)

        text_widget.grid(row=1, column=0, sticky="nsew")
        yscroll.grid(row=1, column=1, sticky="ns")
        xscroll.grid(row=2, column=0, sticky="ew")
        outer.rowconfigure(1, weight=1)
        outer.columnconfigure(0, weight=1)

        text_widget.insert("1.0", raw_value)
        text_widget.configure(state="disabled")

        button_row = ttk.Frame(outer)
        button_row.grid(row=3, column=0, columnspan=2, sticky="e", pady=(8, 0))
        ttk.Button(button_row, text="Close", command=viewer.destroy).pack()

        def apply_theme(event=None):
            if not viewer.winfo_exists():
                return
            palette = self._theme_palette()
            viewer.configure(background=palette["frame_bg"])
            text_widget.configure(
                background=palette["text_bg"],
                foreground=palette["text_fg"],
                selectbackground=palette["select_bg"],
                selectforeground=palette["select_fg"],
                insertbackground=palette["text_fg"],
                highlightbackground=palette["border"],
                highlightcolor=palette["border"],
            )

        apply_theme()
        viewer.bind("<<ThemeChanged>>", apply_theme, add="+")
        text_widget.focus_set()

    def clear(self):
        """Remove all items from the treeview."""
        self.tree.delete(*self.tree.get_children())
        self._raw_values.clear()
        self.tree.column("Value", width=250)

    def disable_selection(self, event):
        if len(self.tree.selection()) > 0:
            self.tree.selection_remove(self.tree.selection()[0])
