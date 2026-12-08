"""Responsive ODL log table with per-tab filtering and background sorting."""
from __future__ import annotations

import queue
import threading
from collections import OrderedDict
import tkinter as tk
from tkinter import ttk

import numpy as np
import pandas as pd

from ode.controllers.log_table_data import (
    COLUMN_FILTER_OPERATORS,
    FilterGroup,
    clone_filter_node,
    filter_positions,
    filter_tree_signature,
    sorted_view,
)
from ode.helpers import pandastablepatch
from ode.helpers.AnimatedGif import AnimatedGif
from .log_filtering import LogFilterMixin


class LogTablePanel(LogFilterMixin, ttk.Frame):
    """Host a large PandasTable without blocking Tk for filter/sort work."""

    FILTER_CACHE_SIZE = 8
    RESULT_POLL_MS = 40

    def __init__(
        self,
        parent=None,
        *,
        dataframe: pd.DataFrame,
        maxcellwidth=900,
        busy_gif: str | None = None,
        show_search: bool = True,
        show_filter_bar: bool = True,
        hide_empty_filter_bar: bool = False,
    ):
        super().__init__(parent)
        self.source_dataframe = dataframe
        self._view_dataframe = dataframe
        self._active_positions: np.ndarray | None = None
        self._query = ""
        self._filter_tree = FilterGroup("And")
        self._filter_editor = None
        self._column_filter_popup = None
        self._sort_columns: tuple[str, ...] = ()
        self._sort_ascending: tuple[bool, ...] = ()
        self._generation = 0
        self._closed = False
        self._results: queue.Queue = queue.Queue()
        self._filter_cache: OrderedDict[str, np.ndarray] = OrderedDict()
        self._poll_id = None
        self._busy_gif = busy_gif
        self.busy_indicator = None
        self._show_search = bool(show_search)
        self._show_filter_bar = bool(show_filter_bar)
        self._hide_empty_filter_bar = bool(hide_empty_filter_bar)
        self._table_row = 1 if self._show_search else 0
        self._filter_bar_row = self._table_row + 1

        self.columnconfigure(0, weight=1)
        self.rowconfigure(self._table_row, weight=1)
        if self._show_search:
            self._build_toolbar()
        else:
            # Filtering/sorting internals still report status, but a correlation
            # pane intentionally has no quick-search toolbar.
            self.search_var = tk.StringVar()
            self.status_label = ttk.Label(self)

        self.table_host = ttk.Frame(self)
        self.table_host.grid(row=self._table_row, column=0, sticky="nsew")
        # Do not assign weight to row/column 0 here. PandasTable.show()
        # reserves row 0 for the column header and column 0 for the row
        # header, then correctly gives row 1 / column 1 the expansion
        # weight for the data canvas. Weighting 0/0 makes the headers
        # expand into the table body (giant gray header/index areas).

        self.table = pandastablepatch.MyTable(
            self.table_host,
            dataframe=dataframe,
            maxcellwidth=maxcellwidth,
            showtoolbar=False,
            showstatusbar=False,
            enable_menus=True,
            editable=False,
            # Long Params/Context_Data values are expensive canvas text items.
            # Rendering is truncated only; model.df keeps the complete value.
            display_max_chars=320,
        )
        self.table._ode_source_dataframe = dataframe
        self.table._ode_log_panel = self
        self.table._ode_sort_callback = self.sort_by_column_indices
        self.table._ode_column_filter_callback = self.column_filter_action
        self.table._ode_column_filter_getter = self.get_column_filter
        self.table._ode_column_filter_operators = COLUMN_FILTER_OPERATORS
        self.table._ode_column_filter_popup_callback = self.open_column_filter_popup
        self.table.adjustColumnWidths()
        self.table.show()

        if self._show_filter_bar:
            self._build_column_filter_bar()

        self._set_status(len(dataframe))
        self._poll_id = self.after(self.RESULT_POLL_MS, self._poll_results)

    def _build_toolbar(self):
        toolbar = ttk.Frame(self, padding=(4, 3))
        toolbar.grid(row=0, column=0, sticky="ew")
        toolbar.columnconfigure(1, weight=1)

        ttk.Label(toolbar, text="Filter:").grid(row=0, column=0, padx=(0, 4))
        self.search_var = tk.StringVar()
        self.search_entry = ttk.Entry(toolbar, textvariable=self.search_var)
        self.search_entry.grid(row=0, column=1, sticky="ew")
        self.search_entry.bind("<Return>", self._submit_filter)
        self.search_entry.bind("<KP_Enter>", self._submit_filter)
        self.search_entry.bind("<Escape>", self._clear_filter_event)

        ttk.Button(toolbar, text="Filter", command=self.apply_filter).grid(
            row=0, column=2, padx=(4, 0)
        )
        ttk.Button(toolbar, text="Clear", command=self.clear_filter).grid(
            row=0, column=3, padx=(4, 0)
        )

        if self._busy_gif:
            # Keep the busy indicator in a fixed toolbar-only slot.  The
            # source GIF is 64x64, so render it at 16x16 here; otherwise its
            # natural size can make the toolbar overlap the PandasTable body.
            self._busy_holder = ttk.Frame(toolbar, width=20, height=20)
            self._busy_holder.grid(row=0, column=4, padx=(8, 0))
            self._busy_holder.grid_propagate(False)

            background = ttk.Style(self).lookup("TFrame", "background")
            self.busy_indicator = AnimatedGif(
                self._busy_holder,
                self._busy_gif,
                0.1,
                background,
                subsample=4,
            )
            self.busy_indicator.place(relx=0.5, rely=0.5, anchor="center")
            self.busy_indicator.place_forget()

        self.status_label = ttk.Label(toolbar, anchor="e")
        self.status_label.grid(row=0, column=5, padx=(10, 0))


    def _submit_filter(self, _event=None):
        self.apply_filter()
        return "break"

    def _clear_filter_event(self, _event=None):
        self.clear_filter()
        return "break"

    def _set_busy(self, busy):
        indicator = self.busy_indicator
        if indicator is None or self._closed:
            return
        if busy:
            indicator.place(relx=0.5, rely=0.5, anchor="center")
            indicator.start()
        else:
            indicator.stop()
            indicator.place_forget()

    def _next_generation(self):
        self._generation += 1
        return self._generation

    def _cancelled(self, generation):
        return self._closed or generation != self._generation

    def _filter_cache_key(self):
        return (self._query.casefold(), filter_tree_signature(self._filter_tree))

    def _update_column_filter_status(self):
        self._rebuild_column_filter_bar()

    def _start_filtering(self, status="Filtering…"):
        generation = self._next_generation()
        self._set_busy(True)
        self.status_label.configure(text=status)
        cache_key = self._filter_cache_key()
        positions = self._filter_cache.get(cache_key)
        if positions is not None:
            self._filter_cache.move_to_end(cache_key)
            self._start_view_worker(generation, positions, cache_key=None)
            return

        filter_tree = clone_filter_node(self._filter_tree)
        thread = threading.Thread(
            target=self._filter_worker,
            args=(generation, self._query, filter_tree, cache_key),
            name="odl_log_filter",
            daemon=True,
        )
        thread.start()

    def apply_filter(self):
        self._query = self.search_var.get().strip()
        self._start_filtering()

    def clear_filter(self):
        self.search_var.set("")
        self._query = ""
        if self._filter_tree.children:
            self._start_filtering(status="Applying column filters…")
        else:
            generation = self._next_generation()
            self._set_busy(True)
            self.status_label.configure(text="Restoring rows…")
            self._start_view_worker(generation, None, cache_key=None)


    def _filter_worker(self, generation, query, filter_tree, cache_key):
        try:
            positions = filter_positions(
                self.source_dataframe,
                query,
                filter_tree=filter_tree,
                cancelled=lambda: self._cancelled(generation),
            )
            if self._cancelled(generation):
                return
            self._results.put((generation, "filter", positions, cache_key, None))
        except Exception as exc:
            self._results.put((generation, "error", None, None, exc))

    def _start_view_worker(self, generation, positions, cache_key=None):
        thread = threading.Thread(
            target=self._view_worker,
            args=(generation, positions, cache_key),
            name="odl_log_view",
            daemon=True,
        )
        thread.start()

    def _view_worker(self, generation, positions, cache_key):
        try:
            if positions is None:
                view = self.source_dataframe
            else:
                view = self.source_dataframe.iloc[positions]

            if self._sort_columns:
                view = sorted_view(view, self._sort_columns, self._sort_ascending)
            if self._cancelled(generation):
                return
            self._results.put((generation, "view", (positions, view), cache_key, None))
        except Exception as exc:
            self._results.put((generation, "error", None, None, exc))

    def sort_by_column_indices(self, column_indices, ascending):
        columns = list(self.table.model.df.columns)
        names = []
        directions = []
        for offset, index in enumerate(column_indices):
            try:
                names.append(columns[int(index)])
                directions.append(bool(ascending[offset]))
            except (IndexError, TypeError, ValueError):
                continue
        if not names:
            return

        self._sort_columns = tuple(names)
        self._sort_ascending = tuple(directions)
        generation = self._next_generation()
        self._set_busy(True)
        self.status_label.configure(text=f"Sorting {len(self._view_dataframe):,} rows…")
        positions = self._active_positions
        self._start_view_worker(generation, positions, cache_key=None)

    def _poll_results(self):
        if self._closed:
            return
        try:
            while True:
                generation, kind, payload, cache_key, error = self._results.get_nowait()
                if generation != self._generation:
                    continue
                if error is not None:
                    self._set_busy(False)
                    self.status_label.configure(text=f"Filter/sort error: {error}")
                    continue

                if kind == "filter":
                    positions = payload
                    if cache_key:
                        self._filter_cache[cache_key] = positions
                        self._filter_cache.move_to_end(cache_key)
                        while len(self._filter_cache) > self.FILTER_CACHE_SIZE:
                            self._filter_cache.popitem(last=False)
                    self.status_label.configure(text="Preparing rows…")
                    self._start_view_worker(generation, positions, cache_key=None)
                elif kind == "view":
                    positions, view = payload
                    self._apply_view(positions, view)
        except queue.Empty:
            pass

        if not self._closed:
            self._poll_id = self.after(self.RESULT_POLL_MS, self._poll_results)

    def _apply_view(self, positions, view):
        if not self.winfo_exists() or not self.table.winfo_exists():
            return
        self._active_positions = positions
        self._view_dataframe = view
        self.table.model.df = view
        self.table.redraw()
        self._set_busy(False)
        self._set_status(len(view))

    def _set_status(self, visible_rows):
        total = len(self.source_dataframe)
        if visible_rows == total and not self._query and not self._filter_tree.children:
            text = f"{total:,} rows"
        else:
            text = f"{visible_rows:,} of {total:,} rows"
        self.status_label.configure(text=text)

    def destroy(self):
        popup = self._column_filter_popup
        if popup is not None:
            try:
                popup.close()
            except tk.TclError:
                pass
            self._column_filter_popup = None

        editor = self._filter_editor
        if editor is not None:
            try:
                editor.destroy()
            except tk.TclError:
                pass
            self._filter_editor = None
        self._set_busy(False)
        self._closed = True
        self._generation += 1
        if self._poll_id is not None:
            try:
                self.after_cancel(self._poll_id)
            except tk.TclError:
                pass
            self._poll_id = None
        try:
            self.table._ode_sort_callback = None
            self.table._ode_column_filter_callback = None
            self.table._ode_column_filter_getter = None
            self.table._ode_column_filter_operators = ()
            self.table._ode_column_filter_popup_callback = None
        except Exception:
            pass
        super().destroy()
