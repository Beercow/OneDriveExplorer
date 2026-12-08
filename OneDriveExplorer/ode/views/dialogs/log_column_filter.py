"""Timeline-Explorer-style value/text filtering popup for ODL log columns."""
from __future__ import annotations

import queue
import threading
import tkinter as tk
from tkinter import ttk

from ode.controllers.log_table_data import COLUMN_FILTER_OPERATORS


class LogColumnFilterPopup(tk.Toplevel):
    """Compact column filter window with Values and Text Filters tabs."""

    def __init__(
        self,
        parent,
        *,
        column: str,
        values_loader,
        value_filter_state=None,
        text_filter=None,
        on_apply_values=None,
        on_apply_text=None,
        on_clear=None,
        x_root: int | None = None,
        y_root: int | None = None,
        on_close=None,
    ):
        super().__init__(parent)
        self.parent = parent
        self.column = str(column)
        self.values_loader = values_loader
        self.value_filter_state = value_filter_state
        self.text_filter = text_filter
        self.on_apply_values = on_apply_values
        self.on_apply_text = on_apply_text
        self.on_clear = on_clear
        self._on_close = on_close
        self._requested_x = x_root
        self._requested_y = y_root

        self._closed = False
        self._values: list[str] = []
        self._selected: set[str] = set()
        self._iid_to_value: dict[str, str] = {}
        self._value_queue: queue.Queue = queue.Queue()
        self._poll_id = None

        self.title(f"Filter - {self.column}")
        self.transient(parent.winfo_toplevel())
        self.geometry("390x465")
        self.minsize(340, 380)
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.bind("<Escape>", lambda _event: self.close())
        self.bind("<Return>", self._apply_current_tab)

        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)
        self._build_ui()
        self.after_idle(self._position_window)
        self.after_idle(self.search_entry.focus_set)
        self._start_loading_values()

    def _build_ui(self):
        body = ttk.Frame(self, padding=6)
        body.grid(row=0, column=0, sticky="nsew")
        body.columnconfigure(0, weight=1)
        body.rowconfigure(0, weight=1)

        self.notebook = ttk.Notebook(body)
        self.notebook.grid(row=0, column=0, sticky="nsew")

        values_tab = ttk.Frame(self.notebook, padding=6)
        values_tab.columnconfigure(0, weight=1)
        values_tab.rowconfigure(1, weight=1)
        self.notebook.add(values_tab, text="Values")

        search_frame = ttk.Frame(values_tab)
        search_frame.grid(row=0, column=0, sticky="ew", pady=(0, 5))
        search_frame.columnconfigure(0, weight=1)
        self.search_var = tk.StringVar()
        self.search_entry = ttk.Entry(search_frame, textvariable=self.search_var)
        self.search_entry.grid(row=0, column=0, sticky="ew")
        self.search_var.trace_add("write", lambda *_args: self._render_values())

        values_frame = ttk.Frame(values_tab)
        values_frame.grid(row=1, column=0, sticky="nsew")
        values_frame.columnconfigure(0, weight=1)
        values_frame.rowconfigure(0, weight=1)

        self.values_tree = ttk.Treeview(
            values_frame,
            columns=(),
            show="tree",
            selectmode="browse",
            takefocus=True,
        )
        self.values_tree.grid(row=0, column=0, sticky="nsew")
        values_scroll = ttk.Scrollbar(
            values_frame,
            orient="vertical",
            command=self.values_tree.yview,
        )
        values_scroll.grid(row=0, column=1, sticky="ns")
        self.values_tree.configure(yscrollcommand=values_scroll.set)
        self.values_tree.bind("<ButtonRelease-1>", self._toggle_clicked_value)
        self.values_tree.bind("<space>", self._toggle_focused_value)

        self.values_status = ttk.Label(values_tab, anchor="w", text="Loading values…")
        self.values_status.grid(row=2, column=0, sticky="ew", pady=(5, 0))

        text_tab = ttk.Frame(self.notebook, padding=10)
        text_tab.columnconfigure(1, weight=1)
        self.notebook.add(text_tab, text="Text Filters")

        ttk.Label(text_tab, text="Column:").grid(row=0, column=0, sticky="w", padx=(0, 8))
        ttk.Label(text_tab, text=self.column).grid(row=0, column=1, sticky="w")

        ttk.Label(text_tab, text="Filter:").grid(row=1, column=0, sticky="w", padx=(0, 8), pady=(12, 0))
        initial_operator = "Contains"
        initial_value = ""
        if self.text_filter:
            initial_operator, initial_value = self.text_filter
            if initial_operator not in COLUMN_FILTER_OPERATORS:
                initial_operator = "Contains"
                initial_value = ""

        self.operator_var = tk.StringVar(value=initial_operator)
        self.operator_combo = ttk.Combobox(
            text_tab,
            textvariable=self.operator_var,
            values=COLUMN_FILTER_OPERATORS,
            state="readonly",
        )
        self.operator_combo.grid(row=1, column=1, sticky="ew", pady=(12, 0))

        ttk.Label(text_tab, text="Value:").grid(row=2, column=0, sticky="w", padx=(0, 8), pady=(8, 0))
        self.text_value_var = tk.StringVar(value=str(initial_value or ""))
        self.text_value_entry = ttk.Entry(text_tab, textvariable=self.text_value_var)
        self.text_value_entry.grid(row=2, column=1, sticky="ew", pady=(8, 0))

        ttk.Label(
            text_tab,
            text="For Is like / Is not like: * = any text, ? = one character",
            wraplength=310,
            justify="left",
        ).grid(row=3, column=0, columnspan=2, sticky="w", pady=(12, 0))

        ttk.Separator(body).grid(row=1, column=0, sticky="ew", pady=(7, 6))
        footer = ttk.Frame(body)
        footer.grid(row=2, column=0, sticky="ew")
        footer.columnconfigure(1, weight=1)

        self.clear_button = ttk.Button(
            footer,
            text="Clear Filter",
            command=self._clear_filter,
        )
        self.clear_button.grid(row=0, column=0, sticky="w")

        buttons = ttk.Frame(footer)
        buttons.grid(row=0, column=2, sticky="e")
        self.apply_button = ttk.Button(buttons, text="Apply", command=self._apply_current_tab)
        self.apply_button.pack(side="left", padx=(0, 6))
        ttk.Button(buttons, text="Close", command=self.close).pack(side="left")

    def _position_window(self):
        try:
            self.update_idletasks()
            width = self.winfo_width()
            height = self.winfo_height()
            screen_w = self.winfo_screenwidth()
            screen_h = self.winfo_screenheight()

            if self._requested_x is None:
                x = self.parent.winfo_rootx() + 40
            else:
                x = int(self._requested_x)
            if self._requested_y is None:
                y = self.parent.winfo_rooty() + 40
            else:
                y = int(self._requested_y)

            x = max(0, min(x, max(0, screen_w - width)))
            y = max(0, min(y, max(0, screen_h - height)))
            self.geometry(f"+{x}+{y}")
        except tk.TclError:
            pass

    @staticmethod
    def _casefold_unique(values):
        unique = []
        seen = set()
        for value in values:
            value = str(value)
            key = value.casefold()
            if key in seen:
                continue
            seen.add(key)
            unique.append(value)
        unique.sort(key=lambda value: (value != "", value.casefold(), value))
        return unique

    def _start_loading_values(self):
        def worker():
            try:
                loaded = self.values_loader()
                values = self._casefold_unique(loaded)
                self._value_queue.put((values, None))
            except Exception as exc:
                self._value_queue.put((None, exc))

        threading.Thread(
            target=worker,
            name="odl_column_filter_values",
            daemon=True,
        ).start()
        self._poll_id = self.after(50, self._poll_values)

    def _poll_values(self):
        if self._closed:
            return
        try:
            values, error = self._value_queue.get_nowait()
        except queue.Empty:
            self._poll_id = self.after(50, self._poll_values)
            return

        self._poll_id = None
        if error is not None:
            self.values_status.configure(text=f"Could not load values: {error}")
            self.apply_button.state(["disabled"])
            return

        self._values = list(values or [])
        mode = None
        active_values = set()
        if self.value_filter_state:
            mode, active_values = self.value_filter_state
            active_values = {str(value).casefold() for value in active_values}

        if mode == "include":
            self._selected = {
                value for value in self._values if value.casefold() in active_values
            }
        elif mode == "exclude":
            self._selected = {
                value for value in self._values if value.casefold() not in active_values
            }
        else:
            self._selected = set(self._values)

        self._render_values()

    def _filtered_values(self):
        query = self.search_var.get().strip().casefold()
        if not query:
            return self._values
        return [value for value in self._values if query in value.casefold()]

    def _all_marker(self):
        if not self._values:
            return "☐"
        count = len(self._selected)
        if count == 0:
            return "☐"
        if count == len(self._values):
            return "☑"
        return "▣"

    def _value_marker(self, value):
        return "☑" if value in self._selected else "☐"

    @staticmethod
    def _display_value(value):
        return "(Blanks)" if value == "" else value

    def _render_values(self):
        if not hasattr(self, "values_tree"):
            return
        tree = self.values_tree
        tree.delete(*tree.get_children())
        self._iid_to_value.clear()

        tree.insert("", "end", iid="__all__", text=f"{self._all_marker()} (All)")

        matches = self._filtered_values()
        for index, value in enumerate(matches):
            iid = f"v{index}"
            self._iid_to_value[iid] = value
            tree.insert(
                "",
                "end",
                iid=iid,
                text=f"{self._value_marker(value)} {self._display_value(value)}",
            )

        if not self._values:
            self.values_status.configure(text="No values")
        else:
            self.values_status.configure(
                text=f"{len(matches):,} matching values ({len(self._values):,} total)"
            )

        if self._selected:
            self.apply_button.state(["!disabled"])
        else:
            self.apply_button.state(["disabled"])

    def _toggle_clicked_value(self, event):
        iid = self.values_tree.identify_row(event.y)
        if iid:
            self._toggle_iid(iid)
        return "break"

    def _toggle_focused_value(self, _event=None):
        iid = self.values_tree.focus()
        if iid:
            self._toggle_iid(iid)
        return "break"

    def _toggle_iid(self, iid):
        if iid == "__all__":
            if len(self._selected) == len(self._values):
                self._selected.clear()
            else:
                self._selected = set(self._values)
        else:
            value = self._iid_to_value.get(iid)
            if value is None:
                return
            if value in self._selected:
                self._selected.remove(value)
            else:
                self._selected.add(value)
        self._render_values()

    def _apply_current_tab(self, _event=None):
        if self.notebook.index(self.notebook.select()) == 0:
            self._apply_values()
        else:
            self._apply_text()
        return "break"

    def _apply_values(self):
        if not self._values or not self._selected:
            return
        if self.on_apply_values is not None:
            ordered = [value for value in self._values if value in self._selected]
            self.on_apply_values(self.column, ordered, list(self._values))
        self.close()

    def _apply_text(self):
        operator = self.operator_var.get().strip()
        value = self.text_value_var.get()
        if not operator:
            return
        if self.on_apply_text is not None:
            self.on_apply_text(self.column, operator, value)
        self.close()

    def _clear_filter(self):
        if self.on_clear is not None:
            self.on_clear(self.column)
        self.close()

    def close(self):
        if self._closed:
            return
        self._closed = True
        if self._poll_id is not None:
            try:
                self.after_cancel(self._poll_id)
            except tk.TclError:
                pass
            self._poll_id = None
        callback = self._on_close
        self._on_close = None
        try:
            self.destroy()
        finally:
            if callback is not None:
                callback(self)
