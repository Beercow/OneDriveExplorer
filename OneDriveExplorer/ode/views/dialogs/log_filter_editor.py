"""Visual editor for nested ODL log-column filters."""
from __future__ import annotations

import math
import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk
from typing import Callable

from ode.controllers.log_table_data import (
    COLUMN_FILTER_OPERATORS,
    FILTER_GROUP_OPERATORS,
    FilterCondition,
    FilterGroup,
    clone_filter_node,
    filter_tree_expression,
)


class LogFilterEditor(tk.Toplevel):
    """Edit a nested filter tree without mutating the active tree until Apply."""

    COMBO_STYLE = "LogFilterEditor.TCombobox"

    def __init__(
        self,
        parent,
        *,
        columns,
        filter_tree: FilterGroup,
        on_apply: Callable[[FilterGroup], None],
    ):
        super().__init__(parent)
        self.title("Filter Editor")
        self.geometry("760x500")
        self.minsize(620, 380)
        self.transient(parent.winfo_toplevel())
        self.protocol("WM_DELETE_WINDOW", self._cancel)

        self.columns = tuple(str(column) for column in columns)
        self.working_tree = clone_filter_node(filter_tree)
        self.on_apply = on_apply
        self._variables = []
        self._default_font = tkfont.nametofont("TkDefaultFont")
        self._configure_combobox_style()

        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)
        self._build_ui()
        self._render_rules()
        self._update_preview()

        self.bind("<Escape>", lambda _event: self._cancel())
        self.bind("<Control-Return>", lambda _event: self._apply())
        self.grab_set()

    def _configure_combobox_style(self):
        """Create a normal ttk Combobox style without the visible arrow element."""
        style = ttk.Style(self)

        def remove_arrow(elements):
            cleaned = []
            for element, options in elements:
                if "downarrow" in element.lower():
                    continue
                options = dict(options)
                children = options.get("children")
                if children:
                    options["children"] = remove_arrow(children)
                cleaned.append((element, options))
            return cleaned

        try:
            layout = style.layout("TCombobox")
            style.layout(self.COMBO_STYLE, remove_arrow(layout))
        except tk.TclError:
            # A custom theme may not expose the standard layout. The editor
            # remains functional; only that theme may retain its arrow artwork.
            pass

    def _filter_background(self):
        style = ttk.Style(self)
        return (
            style.lookup("TFrame", "background")
            or style.lookup("Treeview", "background")
            or self.cget("background")
        )

    def _build_ui(self):
        body = ttk.Frame(self, padding=(8, 8, 8, 4))
        body.grid(row=0, column=0, sticky="nsew")
        body.columnconfigure(0, weight=1)
        body.rowconfigure(0, weight=3)
        body.rowconfigure(2, weight=1)

        rules_shell = ttk.Frame(body)
        rules_shell.grid(row=0, column=0, sticky="nsew")
        rules_shell.columnconfigure(0, weight=1)
        rules_shell.rowconfigure(0, weight=1)

        self.canvas = tk.Canvas(
            rules_shell,
            highlightthickness=0,
            borderwidth=0,
            background=self._filter_background(),
        )
        self.canvas.grid(row=0, column=0, sticky="nsew")
        scrollbar = ttk.Scrollbar(rules_shell, orient="vertical", command=self.canvas.yview)
        scrollbar.grid(row=0, column=1, sticky="ns")
        self.canvas.configure(yscrollcommand=scrollbar.set)

        self.rules_host = ttk.Frame(self.canvas)
        self._canvas_window = self.canvas.create_window(
            (0, 0), window=self.rules_host, anchor="nw"
        )
        self.rules_host.bind("<Configure>", self._sync_scrollregion)
        self.canvas.bind("<Configure>", self._sync_canvas_width)

        ttk.Separator(body).grid(row=1, column=0, sticky="ew", pady=(8, 6))

        preview_frame = ttk.LabelFrame(body, text="Expression", padding=4)
        preview_frame.grid(row=2, column=0, sticky="nsew")
        preview_frame.columnconfigure(0, weight=1)
        preview_frame.rowconfigure(0, weight=1)
        self.preview = tk.Text(
            preview_frame,
            height=5,
            wrap="word",
            relief="flat",
            padx=6,
            pady=6,
            state="disabled",
        )
        self.preview.grid(row=0, column=0, sticky="nsew")
        self._theme_preview()

        buttons = ttk.Frame(body)
        buttons.grid(row=3, column=0, sticky="e", pady=(8, 0))
        ttk.Button(buttons, text="OK", command=self._ok).pack(side="left", padx=(0, 6))
        ttk.Button(buttons, text="Cancel", command=self._cancel).pack(side="left", padx=(0, 6))
        ttk.Button(buttons, text="Apply", command=self._apply).pack(side="left")

    def _theme_preview(self):
        style = ttk.Style(self)
        background = style.lookup("Treeview", "fieldbackground") or style.lookup("TFrame", "background")
        foreground = style.lookup("Treeview", "foreground") or "black"
        self.preview.configure(background=background, foreground=foreground, insertbackground=foreground)

    def _sync_scrollregion(self, _event=None):
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def _sync_canvas_width(self, event):
        self.canvas.itemconfigure(self._canvas_window, width=event.width)

    def _fit_widget_width(self, text, *, minimum=1, padding=1, maximum=None):
        """Return a ttk width that follows the rendered text instead of a fixed box size."""
        text = str(text or "")
        zero_width = max(1, self._default_font.measure("0"))
        padding_width = self._default_font.measure(" " * max(0, padding))
        width = int(math.ceil((self._default_font.measure(text) + padding_width) / zero_width))
        width = max(minimum, width)
        if maximum is not None:
            width = min(maximum, width)
        return width

    def _resize_for_variable(self, widget, variable, *, minimum=1, padding=1, maximum=None):
        try:
            widget.configure(
                width=self._fit_widget_width(
                    variable.get(),
                    minimum=minimum,
                    padding=padding,
                    maximum=maximum,
                )
            )
        except tk.TclError:
            pass

    def _auto_size(self, widget, variable, *, minimum=1, padding=1, maximum=None):
        callback = lambda *_args: self._resize_for_variable(
            widget,
            variable,
            minimum=minimum,
            padding=padding,
            maximum=maximum,
        )
        variable.trace_add("write", callback)
        self._resize_for_variable(
            widget,
            variable,
            minimum=minimum,
            padding=padding,
            maximum=maximum,
        )

    def _post_combobox(self, widget):
        """Open an arrowless readonly Combobox when any part of the field is clicked."""
        if "disabled" in widget.state():
            return "break"
        widget.focus_set()
        try:
            widget.tk.call("ttk::combobox::Post", str(widget))
            self.after_idle(lambda w=widget: self._size_combobox_popdown(w))
        except tk.TclError:
            widget.event_generate("<Alt-Down>")
        return "break"

    def _size_combobox_popdown(self, widget):
        """Keep the closed field compact, but widen the posted list to fit its values."""
        try:
            values = tuple(str(value) for value in widget.cget("values"))
            if not values:
                return

            popdown = widget.tk.call("ttk::combobox::PopdownWindow", str(widget))
            listbox = f"{popdown}.f.l"
            scrollbar = f"{popdown}.f.sb"

            # Tk's ttk::combobox::PlacePopdown() always gives the popup the
            # same pixel width as the combobox.  Resize the *toplevel* after
            # it has been posted so the closed control can remain compact.
            widget.update_idletasks()

            try:
                list_font = tkfont.Font(
                    root=self,
                    font=widget.tk.call(listbox, "cget", "-font"),
                )
            except tk.TclError:
                list_font = self._default_font

            text_width = max(list_font.measure(value) for value in values)
            desired_width = text_width + 18

            # Leave room for the vertical scrollbar when the list is taller
            # than the configured combobox dropdown height.
            try:
                if int(widget.tk.call("winfo", "ismapped", scrollbar)):
                    desired_width += int(
                        widget.tk.call("winfo", "reqwidth", scrollbar)
                    )
            except (tk.TclError, ValueError):
                pass

            desired_width = max(widget.winfo_width(), desired_width)
            screen_width = widget.winfo_screenwidth()
            desired_width = min(desired_width, screen_width)

            x = widget.winfo_rootx()
            y = int(widget.tk.call("winfo", "rooty", popdown))
            height = int(widget.tk.call("winfo", "height", popdown))
            if height <= 1:
                height = int(widget.tk.call("winfo", "reqheight", popdown))

            # Keep the expanded list on-screen when the selector is close to
            # the right edge of the monitor.
            if x + desired_width > screen_width:
                x = max(0, screen_width - desired_width)

            widget.tk.call(
                "wm",
                "geometry",
                popdown,
                f"{desired_width}x{height}+{x}+{y}",
            )
        except (tk.TclError, ValueError):
            pass

    def _clear_combobox_selection(self, widget):
        """Remove the entry-style text highlight after a readonly choice is made."""
        try:
            widget.selection_clear()
            widget.icursor("end")
        except tk.TclError:
            pass

    def _make_selector(self, parent, variable, values, *, minimum=1, padding=1):
        combo = ttk.Combobox(
            parent,
            textvariable=variable,
            values=values,
            state="readonly",
            style=self.COMBO_STYLE,
        )
        self._auto_size(combo, variable, minimum=minimum, padding=padding)
        combo.bind("<Button-1>", lambda _event, widget=combo: self._post_combobox(widget))
        combo.bind(
            "<<ComboboxSelected>>",
            lambda _event, widget=combo: self.after_idle(
                lambda w=widget: self._clear_combobox_selection(w)
            ),
            add="+",
        )
        return combo

    def _show_hover_controls(self, button_specs):
        for button, button_pack in button_specs:
            if not button.winfo_manager():
                button.pack(**button_pack)

    def _hide_hover_controls(self, button_specs):
        for button, _button_pack in button_specs:
            if button.winfo_manager():
                button.pack_forget()

    def _pointer_is_inside(self, widget):
        """Return True when the pointer is over widget or any of its descendants."""
        try:
            current = self.winfo_containing(self.winfo_pointerx(), self.winfo_pointery())
        except tk.TclError:
            return False

        while current is not None:
            if current == widget:
                return True
            current = getattr(current, "master", None)
        return False

    def _bind_hover_controls(self, hover_root, button_specs):
        """Reveal controls while hovering a row/header without changing its layout."""
        def show(_event=None):
            self._show_hover_controls(button_specs)

        def maybe_hide(_event=None):
            self.after_idle(
                lambda root=hover_root, specs=button_specs: (
                    None if self._pointer_is_inside(root) else self._hide_hover_controls(specs)
                )
            )

        def bind_tree(widget):
            widget.bind("<Enter>", show, add="+")
            widget.bind("<Leave>", maybe_hide, add="+")
            for child in widget.winfo_children():
                bind_tree(child)

        bind_tree(hover_root)

    def _post_add_menu(self, button, menu):
        try:
            menu.tk_popup(button.winfo_rootx(), button.winfo_rooty() + button.winfo_height())
        finally:
            try:
                menu.grab_release()
            except tk.TclError:
                pass

    def _render_rules(self):
        for child in self.rules_host.winfo_children():
            child.destroy()
        self._variables.clear()
        self._render_group(self.working_tree, self.rules_host, depth=0, parent=None)
        self.after_idle(self._sync_scrollregion)

    def _render_group(self, group: FilterGroup, parent_widget, *, depth: int, parent: FilterGroup | None):
        group_box = ttk.Frame(parent_widget, padding=(0, 2))
        group_box.pack(fill="x", anchor="nw", padx=(depth * 18, 0))

        header = ttk.Frame(group_box)
        header.pack(fill="x", anchor="w")

        operator_var = tk.StringVar(value=group.operator)
        operator_combo = self._make_selector(
            header,
            operator_var,
            FILTER_GROUP_OPERATORS,
            minimum=3,
        )
        operator_combo.pack(side="left")
        operator_var.trace_add(
            "write",
            lambda *_args, node=group, var=operator_var: self._group_operator_changed(node, var),
        )
        self._variables.append(operator_var)

        controls_slot = ttk.Frame(header)
        controls_slot.pack(side="left", padx=(4, 0))

        add_button = ttk.Button(controls_slot, text="+", width=2)
        add_menu = tk.Menu(add_button, tearoff=False)
        add_menu.add_command(label="Add Condition", command=lambda node=group: self._add_condition(node))
        add_menu.add_command(label="Add Group", command=lambda node=group: self._add_group(node))
        add_button.configure(command=lambda button=add_button, menu=add_menu: self._post_add_menu(button, menu))

        remove_button = ttk.Button(
            controls_slot,
            text="×",
            width=2,
            command=lambda node=group, owner=parent: self._remove_group(owner, node),
        )
        if parent is None:
            remove_button.state(["disabled"])

        group_controls = (
            (add_button, {"side": "left"}),
            (remove_button, {"side": "left", "padx": (2, 0)}),
        )
        for button, button_pack in group_controls:
            button.pack(**button_pack)
        controls_slot.update_idletasks()
        controls_slot.configure(
            width=max(1, controls_slot.winfo_reqwidth()),
            height=max(1, controls_slot.winfo_reqheight()),
        )
        controls_slot.pack_propagate(False)
        self._hide_hover_controls(group_controls)
        self._bind_hover_controls(header, group_controls)

        child_host = ttk.Frame(group_box)
        child_host.pack(fill="x", anchor="nw", pady=(2, 0))
        if not group.children:
            ttk.Label(child_host, text="No conditions", padding=(4, 3)).pack(anchor="w")
            return

        for child in group.children:
            if isinstance(child, FilterGroup):
                self._render_group(child, child_host, depth=1, parent=group)
            else:
                self._render_condition(child, group, child_host, depth=1)

    def _render_condition(self, condition: FilterCondition, owner: FilterGroup, parent_widget, *, depth: int):
        row = ttk.Frame(parent_widget, padding=(0, 2))
        row.pack(fill="x", anchor="nw", padx=(depth * 18, 0))

        default_column = condition.column if condition.column in self.columns else (self.columns[0] if self.columns else "")
        if condition.column != default_column:
            condition.column = default_column

        column_var = tk.StringVar(value=condition.column)
        operator_var = tk.StringVar(value=condition.operator)
        value_var = tk.StringVar(value=condition.value)

        column_combo = self._make_selector(
            row,
            column_var,
            self.columns,
            minimum=1,
        )
        column_combo.grid(row=0, column=0, sticky="w")

        operator_combo = self._make_selector(
            row,
            operator_var,
            COLUMN_FILTER_OPERATORS,
            minimum=1,
        )
        operator_combo.grid(row=0, column=1, sticky="w", padx=(4, 4))

        value_entry = ttk.Entry(row, textvariable=value_var)
        value_entry.grid(row=0, column=2, sticky="w")
        self._auto_size(value_entry, value_var, minimum=8, padding=1, maximum=60)

        controls_slot = ttk.Frame(row)
        controls_slot.grid(row=0, column=3, padx=(4, 0))
        remove_button = ttk.Button(
            controls_slot,
            text="×",
            width=2,
            command=lambda parent=owner, node=condition: self._remove_condition(parent, node),
        )
        row_controls = ((remove_button, {"side": "left"}),)
        remove_button.pack(side="left")
        controls_slot.update_idletasks()
        controls_slot.configure(
            width=max(1, controls_slot.winfo_reqwidth()),
            height=max(1, controls_slot.winfo_reqheight()),
        )
        controls_slot.pack_propagate(False)
        self._hide_hover_controls(row_controls)
        self._bind_hover_controls(row, row_controls)

        column_var.trace_add(
            "write",
            lambda *_args, node=condition, var=column_var: self._condition_changed(node, "column", var),
        )
        operator_var.trace_add(
            "write",
            lambda *_args, node=condition, var=operator_var: self._condition_changed(node, "operator", var),
        )
        value_var.trace_add(
            "write",
            lambda *_args, node=condition, var=value_var: self._condition_changed(node, "value", var),
        )
        self._variables.extend((column_var, operator_var, value_var))

    def _group_operator_changed(self, group, variable):
        value = variable.get()
        if value in FILTER_GROUP_OPERATORS:
            group.operator = value
            self._update_preview()

    def _condition_changed(self, condition, attribute, variable):
        setattr(condition, attribute, variable.get())
        self._update_preview()

    def _add_condition(self, group):
        column = self.columns[0] if self.columns else ""
        group.children.append(FilterCondition(column=column, operator="Contains", value=""))
        self._render_rules()
        self._update_preview()

    def _add_group(self, group):
        column = self.columns[0] if self.columns else ""
        group.children.append(
            FilterGroup("And", [FilterCondition(column=column, operator="Contains", value="")])
        )
        self._render_rules()
        self._update_preview()

    def _remove_condition(self, parent, condition):
        try:
            parent.children.remove(condition)
        except ValueError:
            return
        self._render_rules()
        self._update_preview()

    def _remove_group(self, parent, group):
        if parent is None:
            return
        try:
            parent.children.remove(group)
        except ValueError:
            return
        self._render_rules()
        self._update_preview()

    def _update_preview(self):
        expression = filter_tree_expression(self.working_tree) or "(No column filters)"
        self.preview.configure(state="normal")
        self.preview.delete("1.0", "end")
        self.preview.insert("1.0", expression)
        self.preview.configure(state="disabled")

    def _apply(self):
        self.on_apply(clone_filter_node(self.working_tree))

    def _ok(self):
        self._apply()
        self._cancel()

    def _cancel(self):
        try:
            self.grab_release()
        except tk.TclError:
            pass
        self.destroy()
