"""Structured filtering UI behavior for ODL log tables."""
from __future__ import annotations

import tkinter as tk
from tkinter import simpledialog, ttk


from ode.controllers.log_table_data import (
    FilterCondition,
    FilterGroup,
    clone_filter_node,
    column_value_filter_state,
    direct_condition_for_column,
    iter_filter_condition_paths,
    prune_empty_filter_groups,
    remove_filter_conditions,
    remove_filter_node_at_path,
    replace_column_value_filter,
)
from ode.controllers.log_filter_values import available_column_values
from ode.views.dialogs.log_column_filter import LogColumnFilterPopup
from ode.views.dialogs.log_filter_editor import LogFilterEditor


class LogFilterMixin:
    """Filter bar, editor, and per-column filter popup behavior."""

    def _build_column_filter_bar(self):
        """Create the Timeline-Explorer-style active-filter strip."""
        self.filter_bar = ttk.Frame(self, padding=(4, 3))
        self.filter_bar.grid(
            row=getattr(self, "_filter_bar_row", 2),
            column=0,
            sticky="ew",
        )
        self.filter_bar.columnconfigure(1, weight=1)

        self.clear_filter_bar_button = ttk.Button(
            self.filter_bar,
            text="×",
            width=2,
            takefocus=False,
            command=self.clear_column_filters,
        )
        self.clear_filter_bar_button.grid(
            row=0,
            column=0,
            padx=(0, 4),
            sticky="w",
        )

        self.filter_chip_host = ttk.Frame(self.filter_bar)
        self.filter_chip_host.grid(row=0, column=1, sticky="w")

        self.edit_filter_button = ttk.Button(
            self.filter_bar,
            text="Edit Filter",
            command=self.open_filter_editor,
        )
        self.edit_filter_button.grid(row=0, column=2, padx=(8, 0), sticky="e")

        self._rebuild_column_filter_bar()

    @staticmethod
    def _filter_value_display(value, limit=48):
        text = str(value)
        if len(text) <= limit:
            return text
        return text[: limit - 1] + "…"

    def _rebuild_column_filter_bar(self):
        host = getattr(self, "filter_chip_host", None)
        if host is None or not host.winfo_exists():
            return

        for child in host.winfo_children():
            child.destroy()

        paths = list(iter_filter_condition_paths(self._filter_tree))

        filter_bar = getattr(self, "filter_bar", None)
        if filter_bar is not None and getattr(self, "_hide_empty_filter_bar", False):
            if paths:
                filter_bar.grid()
            else:
                filter_bar.grid_remove()

        clear_button = getattr(self, "clear_filter_bar_button", None)
        if clear_button is not None:
            if paths:
                clear_button.state(["!disabled"])
            else:
                clear_button.state(["disabled"])

        if not paths:
            ttk.Label(host, text="No column filters").pack(side="left")
            return

        self._render_filter_group_bar(self._filter_tree, host, ())

    @staticmethod
    def _value_set_group_summary(group):
        """Return a compact chip summary for header-generated value filters."""
        if not isinstance(group, FilterGroup) or group.operator not in {"Or", "Not Or"}:
            return None
        conditions = list(group.children)
        if len(conditions) < 2:
            return None
        if not all(
            isinstance(condition, FilterCondition)
            and condition.operator == "Equals"
            for condition in conditions
        ):
            return None
        columns = {condition.column for condition in conditions}
        if len(columns) != 1:
            return None
        column = next(iter(columns))
        operator = "Is one of" if group.operator == "Or" else "Is not one of"
        return column, operator, f"{len(conditions)} values"

    def _render_filter_chip(self, host, path, column, operator, value):
        chip = ttk.Frame(host, relief="solid", borderwidth=1, padding=(2, 1))
        chip.pack(side="left")

        ttk.Label(chip, text=str(column)).pack(side="left", padx=(1, 3))
        ttk.Label(chip, text=str(operator)).pack(side="left", padx=(0, 3))
        ttk.Label(
            chip,
            text=self._filter_value_display(value),
        ).pack(side="left", padx=(0, 2))

        close_label = ttk.Label(
            chip,
            text="",
            width=2,
            anchor="center",
            cursor="hand2",
        )
        close_label.pack(side="right", padx=(2, 0))

        self._bind_filter_chip_hover(chip, close_label)
        close_label.bind(
            "<ButtonRelease-1>",
            lambda event, p=path, label=close_label:
                self._remove_hovered_filter(event, p, label),
            add="+",
        )

    def _render_filter_group_bar(self, group, host, path):
        children = list(group.children)
        if not children:
            return

        negated = group.operator in {"Not And", "Not Or"}
        connector = "AND" if group.operator in {"And", "Not And"} else "OR"
        if path:
            if negated:
                ttk.Label(host, text="NOT (").pack(side="left", padx=(4, 2))
            else:
                ttk.Label(host, text="(").pack(side="left", padx=(4, 2))
        elif negated:
            ttk.Label(host, text="NOT").pack(side="left", padx=(0, 4))

        for index, child in enumerate(children):
            if index:
                ttk.Label(host, text=connector).pack(side="left", padx=6)
            child_path = path + (index,)
            if isinstance(child, FilterGroup):
                summary = self._value_set_group_summary(child)
                if summary is not None:
                    self._render_filter_chip(host, child_path, *summary)
                else:
                    self._render_filter_group_bar(child, host, child_path)
            else:
                self._render_filter_chip(
                    host,
                    child_path,
                    child.column,
                    child.operator,
                    child.value,
                )

        if path:
            ttk.Label(host, text=")").pack(side="left", padx=(2, 0))

    def _bind_filter_chip_hover(self, chip, close_label):
        """Show a condition's close × only while the pointer is over that chip."""
        def show_close(_event=None):
            try:
                close_label.configure(text="×")
            except tk.TclError:
                pass

        def schedule_hide(_event=None):
            try:
                self.after_idle(
                    lambda: self._hide_filter_chip_close_if_outside(
                        chip,
                        close_label,
                    )
                )
            except tk.TclError:
                pass

        for widget in (chip, *chip.winfo_children()):
            widget.bind("<Enter>", show_close, add="+")
            widget.bind("<Leave>", schedule_hide, add="+")

    def _hide_filter_chip_close_if_outside(self, chip, close_label):
        """Hide the close × after the pointer actually leaves the whole chip."""
        try:
            pointer_x, pointer_y = self.winfo_pointerxy()
            widget = self.winfo_containing(pointer_x, pointer_y)

            while widget is not None:
                if widget is chip:
                    return
                widget = getattr(widget, "master", None)

            close_label.configure(text="")
        except tk.TclError:
            pass

    def _remove_hovered_filter(self, _event, path, close_label):
        """Remove a chip only when its hover × is visible."""
        try:
            if close_label.cget("text") != "×":
                return "break"
        except tk.TclError:
            return "break"

        self.after_idle(lambda p=tuple(path): self._remove_filter_path(p))
        return "break"

    def _remove_filter_path(self, path):
        if remove_filter_node_at_path(self._filter_tree, tuple(path)):
            self._filter_cache.clear()
            self._update_column_filter_status()
            self._start_filtering(status="Updating column filters…")

    def open_filter_editor(self):
        editor = self._filter_editor
        if editor is not None:
            try:
                if editor.winfo_exists():
                    editor.lift()
                    editor.focus_force()
                    return
            except tk.TclError:
                pass

        editor = LogFilterEditor(
            self,
            columns=self.source_dataframe.columns,
            filter_tree=self._filter_tree,
            on_apply=self.apply_filter_tree,
        )
        self._filter_editor = editor
        editor.bind("<Destroy>", self._filter_editor_destroyed, add="+")

    def _filter_editor_destroyed(self, event):
        if event.widget is self._filter_editor:
            self._filter_editor = None

    def apply_filter_tree(self, filter_tree):
        self._filter_tree = clone_filter_node(filter_tree)
        self._filter_cache.clear()
        self._update_column_filter_status()
        self._start_filtering(status="Applying filter expression…")

    def _load_column_filter_values(self, column, *, query, filter_tree):
        """Return values still available under the active log filters.

        The current column's own structured filter is excluded while computing
        candidates.  This lets an already-filtered column be edited without
        reintroducing values that other active filters have made impossible.
        """
        return available_column_values(
            self.source_dataframe,
            column,
            query,
            filter_tree=filter_tree,
        )

    def _close_column_filter_popup(self, popup=None):
        current = self._column_filter_popup
        if popup is None or current is popup:
            self._column_filter_popup = None

    def open_column_filter_popup(self, column, x_root=None, y_root=None):
        """Open the Values/Text Filters popup for a log-table column."""
        if column not in self.source_dataframe.columns:
            return

        current = self._column_filter_popup
        if current is not None:
            try:
                if current.winfo_exists():
                    current.close()
            except tk.TclError:
                pass

        value_state = column_value_filter_state(self._filter_tree, column)
        text_filter = self.get_column_filter(column)

        # Snapshot the currently applied filter state.  The value loader runs on
        # a worker thread and should not race with later UI edits.
        query_snapshot = self._query
        filter_tree_snapshot = clone_filter_node(self._filter_tree)

        popup = LogColumnFilterPopup(
            self,
            column=column,
            values_loader=lambda col=column, query=query_snapshot, tree=filter_tree_snapshot: (
                self._load_column_filter_values(
                    col,
                    query=query,
                    filter_tree=tree,
                )
            ),
            value_filter_state=value_state,
            text_filter=text_filter,
            on_apply_values=self.apply_column_value_filter,
            on_apply_text=self.apply_column_text_filter,
            on_clear=self.clear_column_filter,
            x_root=x_root,
            y_root=y_root,
            on_close=self._close_column_filter_popup,
        )
        self._column_filter_popup = popup

    def _commit_column_filter_change(self, status):
        self._filter_cache.clear()
        self._update_column_filter_status()
        self._start_filtering(status=status)

    def apply_column_value_filter(self, column, selected_values, all_values):
        if column not in self.source_dataframe.columns:
            return
        replace_column_value_filter(
            self._filter_tree,
            column,
            selected_values,
            all_values,
        )
        self._commit_column_filter_change(f"Filtering {column} values…")

    def apply_column_text_filter(self, column, operator, value):
        if column not in self.source_dataframe.columns:
            return
        remove_filter_conditions(self._filter_tree, column=column)
        prune_empty_filter_groups(self._filter_tree)
        self._filter_tree.children.append(FilterCondition(column, operator, value))
        self._commit_column_filter_change(f"Filtering {column}…")

    def clear_column_filter(self, column):
        if remove_filter_conditions(self._filter_tree, column=column):
            prune_empty_filter_groups(self._filter_tree)
            self._commit_column_filter_change(f"Clearing {column} filter…")

    def get_column_filter(self, column):
        condition = direct_condition_for_column(self._filter_tree, column)
        if condition is None:
            return None
        return condition.operator, condition.value

    def column_filter_action(self, column, action, operator=None):
        if column not in self.source_dataframe.columns:
            return

        if action == "set":
            condition = direct_condition_for_column(self._filter_tree, column)
            initial = condition.value if condition and condition.operator == operator else ""
            value = simpledialog.askstring(
                f"Filter - {column}",
                (
                    f"{column}\n{operator}:\n\n"
                    "Wildcards for 'Is like':  * = any text,  ? = one character"
                ),
                parent=self,
                initialvalue=initial,
            )
            if value is None:
                return
            self.apply_column_text_filter(column, operator, value)
            return

        if action == "clear":
            self.clear_column_filter(column)
            return

        if action == "clear_all":
            self.clear_column_filters()

    def clear_column_filters(self):
        if not self._filter_tree.children:
            return
        self._filter_tree = FilterGroup("And")
        self._filter_cache.clear()
        self._update_column_filter_status()
        if self._query:
            self._start_filtering(status="Clearing column filters…")
        else:
            generation = self._next_generation()
            self._set_busy(True)
            self.status_label.configure(text="Restoring rows…")
            self._start_view_worker(generation, None, cache_key=None)
