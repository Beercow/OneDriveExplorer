"""Navigation hover and event binding helpers for OneDriveExplorer."""


class EventManager:
    def __init__(self, dependencies):
        self._dependencies = dependencies

    def _get(self, name):
        return self._dependencies[name]()

    def on_enter(self, event, label, bg):
        # Lighten the default background color.
        hover_color = self._get("change_color")(bg, 0.3)
        self._get("style").configure(
            f"{label}Hover.TLabel", background=hover_color, foreground="black"
        )

    def on_leave(self, event, label):
        style = self._get("style")
        fg = style.lookup("TLabel", "foreground")
        if fg == "":
            fg = "black"
        style.configure(
            f"{label}Hover.TLabel",
            background=style.lookup("TLabel", "background"),
            foreground=fg,
        )

    def bind_events(self, widget, enter_func, leave_func, click_func):
        widget.bind(
            "<Enter>",
            lambda event, l=widget.cget("text"): enter_func(
                event, l, self._get("bgf")
            ),
        )
        widget.bind(
            "<Leave>",
            lambda event, l=widget.cget("text"): leave_func(event, l),
        )
        widget.bind("<Button-1>", click_func)

    def unbind_events(self, widget):
        widget.unbind("<Enter>")
        widget.unbind("<Leave>")
        widget.unbind("<Button-1>")
