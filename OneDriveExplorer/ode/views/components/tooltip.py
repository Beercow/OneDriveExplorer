import threading
import tkinter as tk
import tkinter.font as tkFont


class ToolTipManager:
    TAB_TOOLTIPS = {
        "Details": (
            "Details\n"
            "  Displays detailed information of the file/folder selected."
        ),
        "Metadata": (
            "Metadata\n"
            "  Displays metadata information of the file selected.\n"
            "  Created by, modified by, etc..."
        ),
        "MetadataJSON": (
            "MetadataJSON\n"
            "  Displays metadata information of image/audio/video\n"
            "  file selected."
        ),
        "filePolicies": (
            "filePolicies\n"
            "  Displays policy information applied to the file selected."
        ),
        "OCR_Data": (
            "OCR_Data\n"
            "  Displays OCR text extracted from the selected file."
        ),
        "Thumbnails": (
            "Thumbnails\n"
            "  Displays thumbnail images and associated metadata for OneDrive items."
        ),
        "Log Entries": (
            "Log Entries\n"
            "  Displays related logs to the file/folder selected. This\n"
            "  will only be populated if OneDrive logs are parsed\n"
            "  along with the <userCid>.dat file."
        ),
        "OneDrive Folders": (
            "OneDrive Folders\n"
            "  Displays the <UserCid>.dat files that have been loaded\n"
            "  and the folder structure of OneDrive."
        ),
        "OneDrive Logs": (
            "ODL Logs\n"
            "  Files contain information used to troubleshoot synchronization\n"
            "  issues in the desktop version of OneDrive."
        ),
    }

    @classmethod
    def tooltip_for_tab(cls, tab_text):
        """Return the tooltip for an exact or dynamically named notebook tab."""
        if not tab_text:
            return None

        tab_text = str(tab_text).strip()
        text = cls.TAB_TOOLTIPS.get(tab_text)
        if text:
            return text

        if tab_text.endswith("Thumbnails"):
            return cls.TAB_TOOLTIPS.get("Thumbnails")
        if tab_text.endswith("Logs"):
            return cls.TAB_TOOLTIPS.get("OneDrive Logs")
        return None

    def __init__(self, search_entry=None):
        self.search_entry = search_entry
        self.tipwindow = None
        self.current_tab = None
        self._after_id = None
        self._after_widget = None

    def _cancel_pending(self):
        if self._after_id is None or self._after_widget is None:
            self._after_id = None
            self._after_widget = None
            return
        try:
            self._after_widget.after_cancel(self._after_id)
        except (tk.TclError, AttributeError):
            pass
        self._after_id = None
        self._after_widget = None

    def _schedule_tip(self, widget, text, delay, flip=False, single=False):
        self._cancel_pending()

        def show():
            self._after_id = None
            self._after_widget = None
            try:
                if not widget.winfo_exists():
                    return
            except (tk.TclError, AttributeError):
                return
            self.show_tip(text, widget, flip, single)

        self._after_widget = widget
        self._after_id = widget.after(delay, show)

    def create_tooltip(
        self,
        widget,
        text,
        flip=False,
        single=False,
        motion=False,
    ):
        """Attach a tooltip without replacing a widget's existing bindings."""
        if motion:
            self._schedule_tip(widget, text, 1000, flip, single)
            return

        def enter(event=None):
            self._schedule_tip(widget, text, 500, flip, single)

        def leave(event=None):
            self.hide_tip()

        widget.bind('<Enter>', enter, add='+')
        widget.bind('<Leave>', leave, add='+')

    def bind_notebook(self, notebook):
        """Bind tab hover tooltips to a notebook exactly once."""
        notebook.bind('<Motion>', self.motion, add='+')
        notebook.bind('<Leave>', self._notebook_leave, add='+')

    def _notebook_leave(self, event=None):
        self.current_tab = None
        self.hide_tip()

    def motion(self, event):
        widget = event.widget

        # Notebook tab lookup is more reliable than testing a theme-specific
        # element name such as "label".  ``index('@x,y')`` raises when the
        # pointer is not over a tab.
        try:
            index = widget.index(f"@{event.x},{event.y}")
            tab_text = widget.tab(index, 'text').strip()
        except (tk.TclError, AttributeError, TypeError):
            tab_text = None

        if tab_text is not None:
            if self.search_entry:
                try:
                    self.search_entry.config(cursor='xterm')
                except tk.TclError:
                    pass

            if self.current_tab == tab_text:
                return

            self.current_tab = tab_text
            self.hide_tip()
            text = self.tooltip_for_tab(tab_text)
            if text:
                self._schedule_tip(widget, text, 700)
            return

        # Search-entry clear button support.
        try:
            element = widget.identify(event.x, event.y)
        except (tk.TclError, AttributeError):
            element = ''

        if element == 'clear':
            if self.search_entry and 'invalid' not in self.search_entry.state():
                self.search_entry.config(cursor='arrow')
            if self.current_tab != '__clear__':
                self.current_tab = '__clear__'
                self.hide_tip()
                self._schedule_tip(widget, 'Clear\n        ', 700, single=True)
            return

        if self.search_entry:
            try:
                self.search_entry.config(cursor='xterm')
            except tk.TclError:
                pass

        self.current_tab = None
        self.hide_tip()

    def show_tip(self, text, widget, flip=False, single=False):
        matches = [
            "start_parsing",
            "live_system",
            "odl",
            "load_project",
            "proj_parse",
        ]

        if self.tipwindow or not text:
            return

        if any(x in str(threading.enumerate()) for x in matches):
            return

        # Pointer-relative placement works for ttk.Notebook even when it has
        # only one tab; no second-tab geometry lookup is required.
        x = widget.winfo_pointerx()
        y = widget.winfo_pointery()

        if flip:
            x -= 330
            y -= 70
        elif not single:
            y += 20

        self.tipwindow = tw = tk.Toplevel(widget)
        tw.wm_overrideredirect(1)
        tw.wm_geometry("+%d+%d" % (x, y))

        text = text.split('\n', 1)
        if len(text) == 1:
            text.append('')
        h = text[1].count('\n') + 2

        if single:
            h = 1

        reg_font = ("Segoe UI", 8, "normal")
        font = tkFont.Font(
            family="Segoe UI",
            size=8,
            weight="normal",
        )

        lines = text[1].split('\n') or ['']
        w = font.measure(max(lines, key=len))
        w2 = font.metrics('linespace')
        h2 = w2 * (text[1].count('\n') + 2)

        if single:
            frame = tk.Frame(
                tw,
                width=w + 20,
                height=h2 - 1,
                background="grey81",
                padx=1,
                pady=1,
            )
        else:
            frame = tk.Frame(
                tw,
                width=w + 20,
                height=h2 + 12,
                background="grey81",
                padx=1,
                pady=1,
            )

        textbox = tk.Text(
            frame,
            height=h,
            font=reg_font,
            padx=8,
            relief="flat",
            bd=0,
            pady=5,
        )

        bold_font = ("Segoe UI", 8, "bold")
        textbox.tag_configure("bold", font=bold_font)
        textbox.tag_configure("regular", font=reg_font)
        textbox.insert('end', text[0] + '\n', 'bold')
        textbox.insert('end', text[1], 'regular')
        textbox.configure(state='disable')

        frame.pack()
        frame.pack_propagate(0)
        textbox.pack()

        tw.after(5000, self.hide_tip)

    def hide_tip(self):
        self._cancel_pending()
        tw = self.tipwindow
        self.tipwindow = None

        if tw:
            try:
                tw.destroy()
            except tk.TclError:
                pass
