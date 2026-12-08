import ast
import tkinter as tk


class NotebookManager:
    """Configure the custom notebook tab close button."""

    def __init__(self, root, style, on_tab_close=None):
        self.root = root
        self.style = style
        self.on_tab_close = on_tab_close
        self._events_bound = False
        self._configure(bind_events=True)

    @staticmethod
    def _iter_layout(layout):
        """Recursively convert a ttk layout to a string representation."""
        elements = ""

        for element, child in layout:
            if "focus" in element:
                for value in child.values():
                    if not isinstance(value, str):
                        elements += NotebookManager._iter_layout(value)
                continue

            elements += f"('{element}', {{"

            for key, value in child.items():
                if isinstance(value, str):
                    elements += f"'{key}': '{value}', "
                else:
                    elements += f"'{key}': ["
                    elements += NotebookManager._iter_layout(value)
                    elements += "]"

            elements += "})"

        return elements

    def _configure(self, bind_events=False):
        notebook_map = self.style.map("TNotebook.Tab")
        self.style.map("CustomNotebook.Tab", **notebook_map)

        try:
            self.style.element_create(
                "close",
                "image",
                "img_close",
                (
                    "active",
                    "pressed",
                    "!disabled",
                    "!invalid",
                    "img_closepressed",
                ),
                (
                    "active",
                    "!disabled",
                    "!invalid",
                    "img_closeactive",
                ),
                ("invalid", "img_blank"),
                border=8,
                sticky="",
            )

            self.style.layout(
                "CustomNotebook",
                [("CustomNotebook.client", {"sticky": "nswe"})],
            )

            layout = self.style.layout("TNotebook.Tab")
            elements = self._iter_layout(layout)

            elements = elements.replace(
                "label', {'sticky': 'nswe', }",
                "label', {'side': 'left', 'sticky': '', }",
            ).replace(
                "label', {'side': 'top'",
                "label', {'side': 'left'",
            ).replace(
                ", })",
                "}), ('Notebook.close', "
                "{'side': 'left', 'sticky': ''})",
            )

            elements = ast.literal_eval(elements)

            try:
                self.style.layout("CustomNotebook.Tab", [elements])
            except Exception:
                self.style.layout("CustomNotebook.Tab", list(elements))

            self.style.configure(
                "CustomNotebook.Tab",
                **self.style.configure("TNotebook.Tab"),
            )
            self.style.configure(
                "CustomNotebook",
                **self.style.configure("TNotebook"),
            )

        except Exception:
            pass

        layout = self.style.layout("TNotebook.Tab")
        no_focus = self._iter_layout(layout)

        no_focus = (
            no_focus
            .replace(")(", "), (")
            .replace(", }", "}")
            .replace(", 'children': []", "")
        )

        no_focus = ast.literal_eval(no_focus)

        try:
            self.style.layout("TNotebook.Tab", [no_focus])
        except Exception:
            self.style.layout("TNotebook.Tab", list(no_focus))

        if bind_events and not self._events_bound:
            self.root.bind(
                "<ButtonPress-1>",
                self._on_close_press,
                True,
            )
            self.root.bind(
                "<ButtonRelease-1>",
                self._on_close_release,
            )
            self._events_bound = True

    @staticmethod
    def _event_notebook_widget(event):
        """Return a live ttk.Notebook for a mouse event, or ``None``.

        Tk can deliver a widget path string instead of a widget object when
        the originating widget is destroyed during the same button-release
        sequence.  Root-level notebook bindings must therefore not assume
        ``event.widget`` is still a live Tk object.
        """
        widget = getattr(event, "widget", None)
        winfo_class = getattr(widget, "winfo_class", None)
        if not callable(winfo_class):
            return None
        try:
            if winfo_class() != "TNotebook" or not widget.winfo_exists():
                return None
        except (AttributeError, tk.TclError):
            return None
        return widget

    def _on_close_press(self, event):
        """Handle a press over a notebook close button."""
        widget = self._event_notebook_widget(event)
        if widget is None:
            return

        x, y = event.x, event.y
        elem = widget.identify(x, y)

        try:
            index = widget.index(f"@{x},{y}")

            if index == 0:
                return

        except Exception:
            return

        if "close" in elem:
            widget.state(["pressed"])
            widget.pressed_index = index

    def _on_close_release(self, event):
        """Handle a release over a notebook close button."""
        widget = self._event_notebook_widget(event)
        if widget is None:
            return

        x, y = event.x, event.y

        if not widget.instate(["pressed"]):
            return

        elem = widget.identify(x, y)

        if "close" not in elem:
            return

        index = widget.index(f"@{x},{y}")

        if index == 0:
            return

        if (
            widget.pressed_index == index
            and self.on_tab_close is not None
        ):
            self.on_tab_close(widget, index)

        widget.state(["!pressed"])
        widget.pressed_index = None


    def configure(self):
        self._configure(bind_events=False)


class EntryManager:
    """Configure the custom search-entry clear button."""

    def __init__(self, style, search_entry, clear_search):
        self.style = style
        self.search_entry = search_entry
        self.clear_search = clear_search
        self._events_bound = False

        self._configure(bind_events=True)

    def _configure(self, bind_events=False):
        entry_map = self.style.map("TEntry")
        self.style.map("CustomEntry", **entry_map)

        try:
            self.style.element_create(
                "clear",
                "image",
                "img_blank",
                (
                    "pressed",
                    "!disabled",
                    "img_closepressed",
                ),
                (
                    "!invalid",
                    "!disabled",
                    "img_close",
                ),
                border=8,
                sticky="",
            )

            self.style.layout(
                "CustomEntry",
                [("CustomEntry.client", {"sticky": "nswe"})],
            )

            self.style.layout(
                "CustomEntry",
                [
                    (
                        "CustomEntry.field",
                        {
                            "sticky": "nswe",
                            "children": [
                                (
                                    "CustomEntry.fieldbackground",
                                    {
                                        "sticky": "nswe",
                                        "children": [
                                            (
                                                "CustomEntry.padding",
                                                {
                                                    "sticky": "nswe",
                                                    "children": [
                                                        (
                                                            "CustomEntry.textarea",
                                                            {
                                                                "side": "left",
                                                                "sticky": "",
                                                            },
                                                        ),
                                                        (
                                                            "CustomEntry.clear",
                                                            {
                                                                "side": "left",
                                                                "sticky": "",
                                                            },
                                                        ),
                                                    ],
                                                },
                                            ),
                                        ],
                                    },
                                ),
                            ],
                        },
                    ),
                ],
            )

            self.style.configure(
                "CustomEntry",
                **self.style.configure("TEntry"),
            )

        except Exception:
            pass

        self.search_entry.state(["invalid"])
        if bind_events and not self._events_bound:
            self.search_entry.bind(
                "<ButtonPress-1>",
                self._on_press,
                True,
            )
            self.search_entry.bind(
                "<ButtonRelease-1>",
                self._on_release,
            )
            self._events_bound = True

    def _on_press(self, event):
        """Handle a press over the entry clear button."""
        if event.widget.winfo_class() != "TEntry":
            return

        widget = event.widget
        elem = widget.identify(event.x, event.y)

        if "invalid" in widget.state():
            return

        if "clear" in elem:
            widget.state(["pressed"])

    def _on_release(self, event):
        """Handle a release over the entry clear button."""
        if event.widget.winfo_class() != "TEntry":
            return

        widget = event.widget

        if not widget.instate(["pressed"]):
            return

        elem = widget.identify(event.x, event.y)

        if "clear" not in elem:
            widget.state(["!pressed"])
            return

        widget.state(["!pressed"])

        self.search_entry.state(["invalid"])
        self.search_entry.delete(0, "end")
        self.clear_search()

    def configure(self):
        self._configure(bind_events=False)
