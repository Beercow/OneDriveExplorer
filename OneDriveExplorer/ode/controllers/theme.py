import colorsys
from tkinter import ttk

from ode.helpers import pandastablepatch


class ThemeManager:
    def __init__(self, dependencies):
        self._dependencies = dependencies
        self._refresh_after_id = None
        self._refreshing = False

    def _get(self, name):
        return self._dependencies[name]()

    def _current_colors(self):
        style = self._get("style")
        bg = style.lookup("TFrame", "background")
        bgf = style.lookup("Treeview", "background")
        fgf = style.lookup("Treeview", "foreground") or "black"
        return bg, bgf, fgf

    def _apply_pane_theme(self, bg, bgf, fgf):
        style = self._get("style")
        pwv = self._get("pwv")
        pwh = self._get("pwh")
        details = self._get("details")
        details_frame = self._get("details_frame")
        file_usage_frame = self._get("file_usage_frame")
        separator = self._get("separator")
        tv_pane_frame = self._get("tv_pane_frame")
        breadcrumb = self._get("breadcrumb")
        message = self._get("message")
        selector_frame = self._get("selector_frame")
        value_label = self._get("value_label")
        la = self._get("la")
        ra = self._get("ra")
        sel_bg = style.lookup("Treeview", "background", state=["selected"])

        pwv.config(background=bg, sashwidth=6)
        pwh.config(background=bgf, sashwidth=6)
        details.config(background=bgf, foreground=fgf, insertbackground=fgf)
        details_frame.refresh_theme(bgf, fgf)

        # FileUsage has several custom tk widgets and Treeview styles of its
        # own.  Refresh the entire panel rather than just its email header.
        try:
            file_usage_frame.update_theme_colors()
        except Exception:
            file_usage_frame.email_header.update_textbox_theme(bgf, fgf)

        separator.config(bg=sel_bg)
        style.configure("Result.Treeview", rowheight=40)
        tv_pane_frame.configure(background=bgf)
        breadcrumb.update_theme()

        # Below are fixes for values explicitly set by the Breeze theme.
        if str(message.cget("background")) == "#eff0f1":
            message["background"] = ""
            message["foreground"] = ""

        for child in selector_frame.winfo_children():
            if isinstance(child, ttk.Label):
                child_bg = child.cget("background")
                if str(child_bg) == "#eff0f1":
                    child.configure(background="", foreground="")

        value_label["background"] = ""
        value_label["foreground"] = ""
        la["background"] = ""
        la["foreground"] = ""
        ra["background"] = ""
        ra["foreground"] = ""

    def _apply_pandastable_theme(self, style):
        """Keep every live PandasTable in sync with the active ttk theme."""
        root = self._get("root")
        for widget in self._iter_widgets(root):
            if isinstance(widget, pandastablepatch.MyTable):
                try:
                    pandastablepatch.apply_ttk_theme(
                        widget,
                        style=style,
                        redraw=True,
                    )
                except Exception:
                    # A table may be disappearing while a theme event is queued.
                    # The next table creation/theme refresh will apply the palette.
                    pass

    def _iter_widgets(self, widget):
        yield widget
        try:
            children = widget.winfo_children()
        except Exception:
            return
        for child in children:
            yield from self._iter_widgets(child)

    def request_refresh(self, event=None, delay=15):
        """Coalesce repeated theme notifications into one Tk-thread refresh.

        ``ttkthemes`` may generate ``<<ThemeChanged>>`` while the menu command
        is still applying style maps.  Older code also performed an immediate
        refresh and a second ``after_idle`` refresh, so a single skin change
        could repaint the Details/FileUsage panes three or more times.
        """
        if self._refresh_after_id is not None:
            return "break" if event is not None else None

        root = self._get("root")
        self._refresh_after_id = root.after(delay, self._run_scheduled_refresh)
        return "break" if event is not None else None

    def _run_scheduled_refresh(self):
        self._refresh_after_id = None
        self.refresh_theme()

    def refresh_theme(self, event=None):
        """Apply one complete live-theme refresh without forcing a Tk flush."""
        if self._refreshing:
            return

        self._refreshing = True
        try:
            style = self._get("style")
            bg, bgf, fgf = self._current_colors()

            style.configure("Custom.TFrame", background=bg)
            style.configure("Treeview", background=bgf, foreground=fgf)
            style.configure(
                "Disabled.TEntry",
                foreground="gray",
                fieldbackground="#bbbbbb",
            )

            self._get("set_theme_colors")(bg, bgf, fgf)
            self._apply_pane_theme(bg, bgf, fgf)
            self._apply_pandastable_theme(style)
        finally:
            self._refreshing = False

    def pane_config(self):
        """Compatibility entry point for callers that refresh pane styling."""
        return self.refresh_theme()


    def fixed_map(self, option):
        style = self._get("style")
        # Returns the style map for 'option' with any styles starting with
        # ("!disabled", "!selected", ...) filtered out

        # style.map() returns an empty list for missing options, so this should
        # be future-safe
        style.layout("Treeview.Item",
                     [('Treeitem.padding', {'sticky': 'nswe', 'children':
                      [('Treeitem.indicator', {'side': 'left', 'sticky': ''}),
                       ('Treeitem.image', {'side': 'left', 'sticky': ''}),
                       # ('Treeitem.focus', {'side': 'left', 'sticky': '', 'children': [
                       ('Treeitem.text', {'side': 'left', 'sticky': ''}),
                       # ]})
                       ],
                     })]
                     )

        style.layout("Treeview", [
            ('Treeview.treearea', {'sticky': 'nswe'})
        ])

        return [elm for elm in style.map("Treeview", query_opt=option)
                if elm[:2] != ("!disabled", "!selected")]


    def change_color(self, hex_color, saturation_factor=0.2, brightness_factor=-0.2, lighten=True):
        root = self._get("root")
        hex_color = str(hex_color).lstrip('#')
        try:
            sbf_rgb = root.winfo_rgb(hex_color)
            hex_color = "{:02X}{:02X}{:02X}".format(sbf_rgb[0] // 256, sbf_rgb[1] // 256, sbf_rgb[2] // 256)
        except Exception:
            pass
        rgb = tuple(int(hex_color[i:i + 2], 16) for i in (0, 2, 4))
        hls = colorsys.rgb_to_hls(*[c / 255.0 for c in rgb])
        if lighten:
            change_hls = (hls[0], min(1, hls[1] + saturation_factor), hls[2])
        else:
            change_hls = (hls[0], max(0, hls[1] - saturation_factor), max(0, hls[2] + brightness_factor))
        change_rgb = tuple(int(c * 255) for c in colorsys.hls_to_rgb(*change_hls))
        change_hex = "#{:02X}{:02X}{:02X}".format(*change_rgb)
        return change_hex


    def update_theme_colors(self, event=None):
        return self.request_refresh(event)


