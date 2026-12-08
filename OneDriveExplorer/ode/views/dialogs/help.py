import os
import tkinter as tk
import tkinter.font as tkFont
import webbrowser
from ctypes import windll
from tkinter import ttk


# Windows API constants
GWL_STYLE = -16
WS_MAXIMIZEBOX = 0x00010000
WS_MINIMIZEBOX = 0x00020000


def get_parent(hwnd):
    """Return the parent window handle."""
    return windll.user32.GetParent(hwnd)


def get_window_long(hwnd, index):
    """Return a window style value."""
    return windll.user32.GetWindowLongW(hwnd, index)


def set_window_long(hwnd, index, value):
    """Set a window style value."""
    return windll.user32.SetWindowLongW(hwnd, index, value)


class Help:
    """Quick, task-oriented help for the desktop GUI."""

    def __init__(self, root, application_path, style):
        self.root = root
        self.application_path = application_path
        self.style = style
        self._manual_visited = False
        self._root_configure_bind = None
        self._win_configure_bind = None
        self._mousewheel_remainder = 0

        self.win = tk.Toplevel(self.root)
        self.win.title("Quick Help")
        self.win.wm_transient(self.root)
        self.win.iconbitmap(
            os.path.join(
                self.application_path,
                "Images",
                "titles",
                "question.ico",
            )
        )
        self.win.grab_set()
        self.win.focus_force()
        self.win.resizable(False, False)
        self.win.protocol("WM_DELETE_WINDOW", self.close_help)

        self.configure_window()

        self.frame = ttk.Frame(self.win, relief="flat")
        self.frame.grid(row=0, column=0, sticky="nsew")
        self.frame.columnconfigure(0, weight=1)
        self.frame.rowconfigure(0, weight=1)

        self.create_text_widget()

        self.win.bind(
            "<<ThemeChanged>>",
            self.update_theme_colors,
            add="+",
        )
        self.update_theme_colors()

        self.win.update_idletasks()
        self.sync_windows()

        self._root_configure_bind = self.root.bind(
            "<Configure>",
            self.sync_windows,
            add="+",
        )
        self._win_configure_bind = self.win.bind(
            "<Configure>",
            self.sync_windows,
            add="+",
        )

    def configure_window(self):
        hwnd = get_parent(self.win.winfo_id())
        old_style = get_window_long(hwnd, GWL_STYLE)
        new_style = old_style & ~WS_MAXIMIZEBOX & ~WS_MINIMIZEBOX
        set_window_long(hwnd, GWL_STYLE, new_style)

    def _theme_palette(self):
        style = ttk.Style(self.win)

        frame_bg = style.lookup("TFrame", "background") or self.win.cget("background")
        text_bg = (
            style.lookup("TEntry", "fieldbackground")
            or style.lookup("Treeview", "background")
            or frame_bg
        )
        text_fg = (
            style.lookup("TEntry", "foreground")
            or style.lookup("Treeview", "foreground")
            or "black"
        )
        select_bg = (
            style.lookup("Treeview", "background", state=["selected"])
            or style.lookup("TEntry", "selectbackground")
            or "#4a6984"
        )
        select_fg = (
            style.lookup("Treeview", "foreground", state=["selected"])
            or style.lookup("TEntry", "selectforeground")
            or "white"
        )
        border = (
            style.lookup("TEntry", "bordercolor")
            or style.lookup("TFrame", "bordercolor")
            or frame_bg
        )

        return {
            "frame_bg": frame_bg,
            "text_bg": text_bg,
            "text_fg": text_fg,
            "select_bg": select_bg,
            "select_fg": select_fg,
            "border": border,
        }

    def _is_dark_color(self, color):
        try:
            red, green, blue = self.win.winfo_rgb(color)
        except tk.TclError:
            return False

        luminance = (
            0.2126 * red
            + 0.7152 * green
            + 0.0722 * blue
        ) / 65535.0
        return luminance < 0.5

    def update_theme_colors(self, _event=None):
        """Apply the active ttk theme to the classic Tk help text widget."""
        palette = self._theme_palette()

        try:
            self.win.configure(background=palette["frame_bg"])
        except tk.TclError:
            pass

        if hasattr(self, "text_widget"):
            try:
                self.text_widget.configure(
                    background=palette["text_bg"],
                    foreground=palette["text_fg"],
                    insertbackground=palette["text_fg"],
                    selectbackground=palette["select_bg"],
                    selectforeground=palette["select_fg"],
                    highlightbackground=palette["border"],
                    highlightcolor=palette["select_bg"],
                )
                self.text_widget.tag_configure(
                    "heading",
                    foreground=palette["text_fg"],
                )

                dark = self._is_dark_color(palette["text_bg"])
                if self._manual_visited:
                    link_color = "#D6A5FF" if dark else "#7A3E9D"
                else:
                    link_color = "#66B3FF" if dark else "#0563C1"
                self.text_widget.tag_configure(
                    "manual_tag",
                    foreground=link_color,
                    underline=True,
                )
            except tk.TclError:
                pass

        return None

    def _insert_section(self, heading, lines):
        self.text_widget.insert(tk.END, heading + "\n", ("heading",))
        for line in lines:
            self.text_widget.insert(tk.END, f"  • {line}\n")
        self.text_widget.insert(tk.END, "\n")

    def create_text_widget(self):
        default_font = tkFont.nametofont("TkDefaultFont")
        bold_font = default_font.copy()
        bold_font.configure(weight="bold")

        self.text_widget = tk.Text(
            self.frame,
            wrap="word",
            width=92,
            height=31,
            relief="flat",
            borderwidth=0,
            highlightthickness=1,
            padx=10,
            pady=10,
            font=default_font,
            state="normal",
        )
        self.scrollbar = ttk.Scrollbar(
            self.frame,
            orient="vertical",
            command=self.text_widget.yview,
        )
        self.text_widget.configure(yscrollcommand=self.scrollbar.set)

        self.text_widget.bindtags(
            (
                str(self.text_widget),
                str(self.root),
                "all",
            )
        )
        self.text_widget.bind("<MouseWheel>", self._on_mousewheel, add="+")
        self.text_widget.bind("<Button-4>", self._on_mousewheel, add="+")
        self.text_widget.bind("<Button-5>", self._on_mousewheel, add="+")

        self.text_widget.tag_configure("heading", font=bold_font)

        self._insert_section(
            "Getting started",
            [
                "Load a complete profile: File > OneDrive metadata > Profile  (Ctrl+O)",
                "Load specific artifacts: File > OneDrive metadata > Load Individual Files",
                "Import previous output: File > OneDrive metadata > Import Saved Data > Import JSON / Import CSV",
                "Examine the live system: run OneDriveExplorer as Administrator, then choose File > Live system",
            ],
        )
        self._insert_section(
            "Navigate and inspect",
            [
                "Select a folder in the left pane; its files and subfolders appear in the middle pane.",
                "Select a file/folder to view Details, Metadata, OCR, sharing, and other available tabs.",
                "Right-click a folder/file for Copy Name, Copy Path, Copy Details, Log Entries, and other available actions.",
                "Use the main search box and press Enter; double-click a result to jump to the matching item.",
            ],
        )
        self._insert_section(
            "ODL logs and filtering",
            [
                "Enable ODL support: Options > Preferences > Enable ODL log parsing.",
                "Load logs: File > OneDrive logs > Load ODL logs, or import a previously exported ODL CSV.",
                "Right-click a Log-table column header and choose Filter <column>... for Values or Text Filters.",
                "Active structured filters appear at the bottom of the Log tab and can be edited or removed individually.",
                "If log correlation is enabled, selecting a OneDrive item populates Log Entries in the background; you can keep navigating while it runs.",
                "Double-click long table cells such as RAW_REMAINDER_HEX to open the full cell-content viewer.",
            ],
        )
        self._insert_section(
            "FileUsageSync and thumbnails",
            [
                "Use the FileUsageSync category buttons and Profile selector to review Email, Meetings, Events, Chat, Notes, and SharePoint activity.",
                "Meeting/Event/Chat/Notes views show Participants when participant data is available.",
                "Double-click a thumbnail to open the image viewer; right-click a thumbnail row to copy the row or export the image.",
            ],
        )
        self._insert_section(
            "Projects and exports",
            [
                "Save a working session: File > Project > SaveAs. Reopen it later with File > Project > Load  (Alt+2).",
                "After a project has a save path, use File > Project > Save  (Alt+S).",
                "Export the OneDrive folder tree as PNG or PDF from File > Export 'OneDrive Folders'.",
                "Automatic CSV / JSON / HTML output and the output directory are configured in Options > Preferences.",
            ],
        )
        self._insert_section(
            "Diagnostics and appearance",
            [
                "View > Messages  (Ctrl+M) shows informational messages, warnings, and errors from the current session.",
                "View > CStructs shows the loaded ODL CStruct definitions after startup initialization completes.",
                "Options > Skins changes the application theme; Options > Font changes the application font.",
                "Options > Sync with Github refreshes the bundled ODL CStruct definitions.",
            ],
        )
        self._insert_section(
            "Keyboard shortcuts",
            [
                "Ctrl+O  Load OneDrive profile",
                "Ctrl+M  Open Messages",
                "Alt+0   Unload all OneDrive metadata",
                "Alt+2   Load project",
                "Alt+S   Save current project",
            ],
        )

        self.text_widget.insert(tk.END, "Need more detail?  ", ("heading",))
        self.text_widget.insert(tk.END, "Open the full OneDriveExplorer user manual", ("manual_tag",))
        self.text_widget.insert(tk.END, ".\n")

        self.text_widget.tag_bind(
            "manual_tag",
            "<Button-1>",
            self.open_manual,
        )
        self.text_widget.tag_bind(
            "manual_tag",
            "<Enter>",
            lambda event: self.text_widget.config(cursor="hand2"),
        )
        self.text_widget.tag_bind(
            "manual_tag",
            "<Leave>",
            lambda event: self.text_widget.config(cursor=""),
        )

        self.text_widget.configure(state="disabled")

        self.text_widget.grid(
            row=0,
            column=0,
            padx=(10, 0),
            pady=10,
            sticky="nsew",
        )
        self.scrollbar.grid(
            row=0,
            column=1,
            padx=(0, 10),
            pady=10,
            sticky="ns",
        )

    def _on_mousewheel(self, event):
        """Scroll Quick Help without restoring Tk Text class bindings."""
        if getattr(event, "num", None) == 4:
            self.text_widget.yview_scroll(-1, "units")
            return "break"
        if getattr(event, "num", None) == 5:
            self.text_widget.yview_scroll(1, "units")
            return "break"

        delta = int(getattr(event, "delta", 0) or 0)
        if not delta:
            return None

        # Windows normally reports +/-120 per wheel notch.  Some mice and
        # touchpads report smaller deltas, so retain the remainder until a
        # complete scroll unit has accumulated.
        self._mousewheel_remainder += delta
        units = int(self._mousewheel_remainder / 120)
        if units:
            self.text_widget.yview_scroll(-units, "units")
            self._mousewheel_remainder -= units * 120

        return "break"

    def open_manual(self, event=None):
        manual_path = os.path.join(
            self.application_path,
            "ode",
            "helpers",
            "Manual",
            "OneDriveExplorerManual.html",
        )

        webbrowser.open_new_tab(manual_path)
        self._manual_visited = True
        self.update_theme_colors()

    def sync_windows(self, event=None):
        if not self.win.winfo_exists():
            return

        x = self.root.winfo_x()
        y = self.root.winfo_y()

        qw = self.win.winfo_width()
        qh = self.win.winfo_height()

        w = self.root.winfo_width()
        h = self.root.winfo_height()

        self.win.geometry(
            "+%d+%d"
            % (
                x + w / 2 - qw / 2,
                y + h / 2 - qh / 2,
            )
        )

    def close_help(self):
        if self._root_configure_bind:
            try:
                self.root.unbind("<Configure>", self._root_configure_bind)
            except tk.TclError:
                pass
        if self._win_configure_bind:
            try:
                self.win.unbind("<Configure>", self._win_configure_bind)
            except tk.TclError:
                pass
        self.win.destroy()
