"""Font selection and application for the OneDriveExplorer GUI."""
import tkinter as tk
from pandastable import config
from ode.helpers import pandastablepatch


class FontManager:
    def __init__(self, dependencies):
        self._dependencies = dependencies

    def _get(self, name):
        return self._dependencies[name]()

    def split_font(self, font):
        parts = []
        bracket_level = 0
        current = []
        # trick to remove special-case of trailing chars
        for c in (font + " "):
            if c == " " and bracket_level == 0:
                parts.append("".join(current))
                current = []
            else:
                if c == "{":
                    bracket_level += 1
                elif c == "}":
                    bracket_level -= 1
                current.append(c)

        if len(parts) == 2:
            parts.append('')

        return parts

    def font_changed(self, font):
        self._get('root').tk.call('tk', 'fontchooser', 'configure', '-font', font)
        self._get('set_default_font')(font)
        pandastablepatch.default_font = font
        self._get('details').config(font=font)
        font = self.split_font(font)
        options = {'font': font[0],
                   'fontsize': font[1],
                   'fontstyle': ' '.join(font[2:])
                   }
        # Tables can live in any notebook tab, not just the Log Entries frame.
        # Update existing tables in place without rebuilding or reloading tabs.
        for item in self._iter_widgets(self._get('root')):
            if isinstance(item, pandastablepatch.MyTable):
                config.apply_options(options, item)
                item.redraw()
        self._get('style').configure('Result.Treeview', rowheight=40)
        self._get('menu_data')['font'] = self._get('default_font')
        self._get('details_frame').update_font()
        self._get('save_settings')()

    def _iter_widgets(self, widget):
        """Visit currently instantiated widgets, including inactive notebook tabs."""
        yield widget
        for child in widget.winfo_children():
            yield from self._iter_widgets(child)

    def apply_font_to_all(self, widget, font_obj):
        """Recursively apply the font to all child widgets."""
        try:
            widget["font"] = font_obj
        except tk.TclError:
            pass  # Some ttk widgets don't accept "font" directly

        for child in widget.winfo_children():
            self.apply_font_to_all(child, font_obj)
