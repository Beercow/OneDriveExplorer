# OneDriveExplorer
# Copyright (C) 2022
#
# This file is part of OneDriveExplorer
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.
#

import tkinter as tk
from tkinter import ttk
import tkinter.font as tkFont
import re
import numpy as np
from pandastable import Table
from pandastable.data import TableModel
from pandastable.headers import ColumnHeader


root = ''
default_font = ''
application_path = ''
asc_img = ''
desc_img = ''

def _theme_color(style, style_name, option, *, state=None, fallback=''):
    """Return a usable ttk style color, falling back cleanly when unset."""
    try:
        value = style.lookup(style_name, option, state=state or ())
    except (tk.TclError, TypeError):
        value = ''
    return str(value or fallback)


def _blend_theme_colors(color_a, color_b, ratio=0.5):
    """Blend two Tk colors and return a hex value."""
    tk_root = root
    if not tk_root:
        return color_a or color_b

    try:
        a = tk_root.winfo_rgb(color_a)
        b = tk_root.winfo_rgb(color_b)
    except (tk.TclError, TypeError):
        return color_a or color_b

    ratio = max(0.0, min(1.0, float(ratio)))
    mixed = tuple(
        round(((left * (1.0 - ratio)) + (right * ratio)) / 257)
        for left, right in zip(a, b)
    )
    return '#{:02X}{:02X}{:02X}'.format(*mixed)


def get_ttk_theme_options(style=None):
    """Map the active ttk/ttkthemes palette to PandasTable colors."""
    style = style or ttk.Style()

    frame_bg = _theme_color(style, 'TFrame', 'background', fallback='#F0F0F0')
    cell_bg = _theme_color(style, 'Treeview', 'background', fallback=frame_bg)
    text_fg = _theme_color(style, 'Treeview', 'foreground', fallback='black')

    selected_bg = _theme_color(
        style,
        'Treeview',
        'background',
        state=('selected',),
        fallback=_theme_color(style, 'TButton', 'background', fallback=cell_bg),
    )

    heading_bg = _theme_color(
        style,
        'Treeview.Heading',
        'background',
        fallback=_theme_color(style, 'TButton', 'background', fallback=frame_bg),
    )
    heading_fg = _theme_color(
        style,
        'Treeview.Heading',
        'foreground',
        fallback=_theme_color(style, 'TButton', 'foreground', fallback=text_fg),
    )
    entry_bg = _theme_color(
        style,
        'TEntry',
        'fieldbackground',
        fallback=cell_bg,
    )

    grid = _theme_color(style, 'Treeview', 'bordercolor')
    if not grid:
        grid = _theme_color(style, 'TSeparator', 'background')
    if not grid:
        grid = _blend_theme_colors(cell_bg, text_fg, 0.18)

    # PandasTable does not have a separate selected-text color, so keep
    # secondary selection fills slightly softer while preserving the theme hue.
    multi_bg = _blend_theme_colors(cell_bg, selected_bg, 0.65)
    col_bg = _blend_theme_colors(cell_bg, selected_bg, 0.45)

    return {
        'cellbackgr': cell_bg,
        'entrybackgr': entry_bg,
        'textcolor': text_fg,
        'grid_color': grid,
        'rowselectedcolor': selected_bg,
        'multipleselectioncolor': multi_bg,
        'boxoutlinecolor': selected_bg,
        'colselectedcolor': col_bg,
        'colheaderbgcolor': heading_bg,
        'colheaderfgcolor': heading_fg,
        'rowheaderbgcolor': heading_bg,
        'rowheaderfgcolor': heading_fg,
    }


def apply_ttk_theme(table, style=None, redraw=True):
    """Apply the current ttk/ttkthemes palette to a PandasTable instance."""
    options = get_ttk_theme_options(style)
    for name, value in options.items():
        setattr(table, name, value)

    # Header canvases are created by Table.show(), so update them in place
    # when a live theme change occurs.
    rowheader = getattr(table, 'rowheader', None)
    if rowheader is not None and _widget_exists(rowheader):
        rowheader.bgcolor = options['rowheaderbgcolor']
        # pandastable.headers.RowHeader.redraw() reads ``fgcolor``.
        rowheader.fgcolor = options['rowheaderfgcolor']
        rowheader.configure(bg=options['rowheaderbgcolor'])

    colheader = getattr(table, 'colheader', None)
    if colheader is not None and _widget_exists(colheader):
        colheader.bgcolor = options['colheaderbgcolor']
        # pandastable.headers.ColumnHeader.redraw() reads ``fgcolor``.
        colheader.fgcolor = options['colheaderfgcolor']
        colheader.colselectedcolor = options['colselectedcolor']
        colheader.configure(bg=options['colheaderbgcolor'])

    rowindexheader = getattr(table, 'rowindexheader', None)
    if rowindexheader is not None and _widget_exists(rowindexheader):
        rowindexheader.bgcolor = options['rowheaderbgcolor']
        rowindexheader.textcolor = options['rowheaderfgcolor']
        rowindexheader.configure(bg=options['rowheaderbgcolor'])

    if _widget_exists(table):
        table.configure(bg=options['cellbackgr'])
        if redraw and hasattr(table, 'colheader'):
            table.redraw()

            # ColumnHeader/RowHeader redraws use hard-coded white divider
            # outlines in pandastable. Recolor those newly created canvas
            # items after each live theme redraw so they follow the ttk grid.
            if colheader is not None and _widget_exists(colheader):
                try:
                    colheader.itemconfigure('gridline', fill=options['grid_color'])
                except tk.TclError:
                    pass
            if rowheader is not None and _widget_exists(rowheader):
                try:
                    rowheader.itemconfigure('rowheader', outline=options['grid_color'])
                except tk.TclError:
                    pass

    return options


def _widget_exists(widget):
    """Return True only while the Tk command backing *widget* still exists.

    Tk can deliver a queued ``<Configure>`` event after a child widget has
    already been destroyed.  PandasTable binds its resize handler to the
    *parent* frame, so that callback can outlive the table canvas itself when
    ODE reuses a frame (for example the Log Entries pane).
    """
    if widget is None:
        return False
    try:
        return bool(widget.winfo_exists())
    except tk.TclError:
        return False


def _stale_widget_error(exc):
    """Return True for Tcl errors caused by a widget being torn down."""
    message = str(exc).lower()
    return (
        "invalid command name" in message
        or "bad window path name" in message
        or "can't invoke" in message and "destroyed" in message
    )


def MypopupMenu(self, event):
    df = self.table.model.df
    if len(df.columns) == 0:
        return
    multicols = list(self.table.multiplecollist)
    if not multicols:
        current = getattr(self.table, "currentcol", -1)
        if 0 <= current < len(df.columns):
            multicols = [current]
    if not multicols:
        return
    colnames = list(df.columns[multicols])[:4]
    colnames = [str(i)[:20] for i in colnames]
    if len(colnames) > 2:
        colnames = ','.join(colnames[:2])+'+%s others' % str(len(colnames)-2)
    else:
        colnames = ','.join(colnames)
    popupmenu = tk.Menu(self, tearoff=0)
    formatmenu = tk.Menu(popupmenu, tearoff=0)
    highlightmenu = tk.Menu(formatmenu, tearoff=0)
    udmenu = tk.Menu(formatmenu, tearoff=0)

    formatmenu.add_cascade(label="Highlight Cell Rules", menu=highlightmenu)
    formatmenu.add_cascade(label="Unique/Duplicate Rules", menu=udmenu)
    formatmenu.add_command(label="Manage Rules...")
    highlightmenu.add_command(label="Greater Than...")
    highlightmenu.add_command(label="Less Than...")
    highlightmenu.add_command(label="Between...")
    highlightmenu.add_command(label="Equal To...")
    highlightmenu.add_command(label="Text That Contains...")
    highlightmenu.add_command(label="Custom Condition...")
    udmenu.add_command(label="Unique Values...")
    udmenu.add_command(label="Duplicate Values...")

    def popupFocusOut(event):
        popupmenu.unpost()
    def run_sort(ascending):
        callback = getattr(self.table, "_ode_sort_callback", None)
        if callback is not None:
            callback(tuple(multicols), tuple(bool(value) for value in ascending))
            return
        self.table.sortTable(ascending=ascending)

    popupmenu.add_command(label="Sort by " + colnames, image=asc_img, compound='left',
                          command=lambda: run_sort([1 for i in multicols]))
    popupmenu.add_command(label="Sort by " + colnames, image=desc_img, compound='left',
                          command=lambda: run_sort([0 for i in multicols]))

    column_filter_callback = getattr(self.table, "_ode_column_filter_callback", None)
    if column_filter_callback is not None:
        clicked_col = None
        try:
            candidate = self.table.get_col_clicked(event)
            if 0 <= int(candidate) < len(df.columns):
                clicked_col = int(candidate)
        except (AttributeError, TypeError, ValueError):
            pass
        if clicked_col is None and multicols:
            clicked_col = int(multicols[0])

        if clicked_col is not None:
            column_name = str(df.columns[clicked_col])
            popupmenu.add_separator()

            filter_popup_callback = getattr(
                self.table,
                "_ode_column_filter_popup_callback",
                None,
            )
            if filter_popup_callback is not None:
                popup_x = int(event.x_root)
                popup_y = int(event.y_root)
                popupmenu.add_command(
                    label=f"Filter {column_name}…",
                    command=lambda col=column_name, x=popup_x, y=popup_y:
                        filter_popup_callback(col, x, y),
                )

                getter = getattr(self.table, "_ode_column_filter_getter", None)
                active = getter(column_name) if getter is not None else None
                if active:
                    operator, value = active
                    display_value = str(value)
                    if len(display_value) > 40:
                        display_value = display_value[:39] + "…"
                    popupmenu.add_command(
                        label=f"Active: {operator} {display_value!r}",
                        state="disabled",
                    )
                popupmenu.add_command(
                    label=f"Clear filter on {column_name}",
                    command=lambda col=column_name: column_filter_callback(col, "clear"),
                )
                popupmenu.add_command(
                    label="Clear all column filters",
                    command=lambda col=column_name: column_filter_callback(col, "clear_all"),
                )
            else:
                filtermenu = tk.Menu(popupmenu, tearoff=0)
                operators = tuple(getattr(self.table, "_ode_column_filter_operators", ()))
                for operator in operators:
                    filtermenu.add_command(
                        label=operator,
                        command=lambda op=operator, col=column_name: column_filter_callback(
                            col, "set", op
                        ),
                    )

                getter = getattr(self.table, "_ode_column_filter_getter", None)
                active = getter(column_name) if getter is not None else None
                if active:
                    operator, value = active
                    filtermenu.add_separator()
                    display_value = str(value)
                    if len(display_value) > 40:
                        display_value = display_value[:39] + "…"
                    filtermenu.add_command(
                        label=f"Active: {operator} {display_value!r}",
                        state="disabled",
                    )
                    filtermenu.add_command(
                        label=f"Clear filter on {column_name}",
                        command=lambda col=column_name: column_filter_callback(col, "clear"),
                    )

                filtermenu.add_separator()
                filtermenu.add_command(
                    label="Clear all column filters",
                    command=lambda col=column_name: column_filter_callback(col, "clear_all"),
                )
                popupmenu.add_cascade(label=f"Filter {column_name}", menu=filtermenu)
#    popupmenu.add_separator()
#    popupmenu.add_command(label="Group By This Column")
#    popupmenu.add_command(label="Hide Group By Box")
#    popupmenu.add_separator()
#    popupmenu.add_command(label="Hide This Column")
#    popupmenu.add_command(label="Column Chooser")
#    popupmenu.add_command(label="Best Fit")
#    popupmenu.add_command(label="Best Fit (all columns)")
#    popupmenu.add_separator()
#    popupmenu.add_command(label="Filter Editor...")
#    popupmenu.add_command(label="Hide Auto Filter Row")
#    popupmenu.add_separator()
#    popupmenu.add_cascade(label="Conditional Formatting", menu=formatmenu)
    popupmenu.bind("<FocusOut>", popupFocusOut)
    popupmenu.focus_set()
    popupmenu.post(event.x_root, event.y_root)
    return popupmenu


# disables row header popup
def Myhandle_right_click(self, event):
    """respond to a right click"""
    return


# Custom column header popup
ColumnHeader.popupMenu = MypopupMenu
# disables row header popup
# RowHeader.handle_right_click = Myhandle_right_click


class MyTable(Table):
    """Custom table class inherits from Table. You can then override required methods"""
    def __init__(self, parent=None, model=None, dataframe=None,
                 width=None, height=None,
                 rows=20, cols=5, showtoolbar=False, showstatusbar=False,
                 editable=True, enable_menus=True,
                 display_max_chars=None,
                 **kwargs):
        self.display_max_chars = display_max_chars
        Table.__init__(self, parent, model, dataframe,
                       width, height,
                       rows, cols, showtoolbar, showstatusbar,
                       editable, enable_menus,
                       **kwargs)
        if dataframe is not None:
            self.model = MyTableModel(
                dataframe=dataframe,
                display_max_chars=display_max_chars,
            )
        elif model is not None:
            self.model = model
        else:
            self.model = MyTableModel(
                rows=rows,
                columns=cols,
                display_max_chars=display_max_chars,
            )

        # PandasTable is Canvas-based and does not inherit ttk theme colors.
        # Seed every new table from the active ttkthemes palette.
        apply_ttk_theme(self, redraw=False)
        return

    # removed Control-f
    def doBindings(self):
        """Bind keys and mouse clicks, this can be overriden"""

        self.bind("<Button-1>", self.handle_left_click)
        self.bind("<Double-Button-1>", self.handle_double_click)
        self.bind("<Control-Button-1>", self.handle_left_ctrl_click)
        self.bind("<Shift-Button-1>", self.handle_left_shift_click)

        self.bind("<ButtonRelease-1>", self.handle_left_release)
        if self.ostyp == 'darwin':
            # For mac we bind Shift, left-click to right click
            self.bind("<Button-2>", self.handle_right_click)
            self.bind('<Shift-Button-1>', self.handle_right_click)
        else:
            self.bind("<Button-3>", self.handle_right_click)

        self.bind('<B1-Motion>', self.handle_mouse_drag)
        # self.bind('<Motion>', self.handle_motion)

        self.bind("<Control-c>", self.copy)
        # self.bind("<Control-x>", self.deleteRow)
        # self.bind("<Delete>", self.clearData)
        self.bind("<Control-v>", self.paste)
        self.bind("<Control-a>", self.selectAll)
        # self.bind("<Control-f>", self.findText)

        self.bind("<Right>", self.handle_arrow_keys)
        self.bind("<Left>", self.handle_arrow_keys)
        self.bind("<Up>", self.handle_arrow_keys)
        self.bind("<Down>", self.handle_arrow_keys)
        # Keep keyboard navigation local to the live table.  Global bindings
        # retain bound methods after a table is destroyed and can later call
        # into a dead Tk command from an unrelated widget.
        self.bind("<KP_8>", self.handle_arrow_keys)
        self.bind("<Return>", self.handle_arrow_keys)
        self.bind("<KP_Enter>", self.handle_arrow_keys)
        self.bind("<Tab>", self.handle_arrow_keys)
        # if 'windows' in self.platform:
        self.bind("<MouseWheel>", self.mouse_wheel)
        self.bind('<Button-4>', self.mouse_wheel)
        self.bind('<Button-5>', self.mouse_wheel)
        self.focus_set()
        return

    def drawText(self, row, col, text, *args, **kwargs):
        """Draw a bounded display string while preserving full model data.

        PandasTable sends the complete cell value to Tk for every visible cell.
        ODL Params/Context_Data values can be many kilobytes long even though
        the canvas clips them to the cell width.  Capping only the canvas text
        materially reduces scroll/redraw work; copy/double-click/filter/save
        still use the untouched dataframe value.
        """
        limit = self.display_max_chars
        if limit and isinstance(text, str) and len(text) > limit:
            text = text[: max(1, int(limit) - 1)] + "…"
        return Table.drawText(self, row, col, text, *args, **kwargs)

    def sortTable(self, columnIndex=None, ascending=1, index=False):
        """Route log-tab sorts to the background sorter when configured."""
        callback = getattr(self, "_ode_sort_callback", None)
        if callback is not None and not index:
            columns = self.multiplecollist if columnIndex is None else columnIndex
            if isinstance(columns, int):
                columns = [columns]
            columns = list(columns or [])
            if not columns and 0 <= getattr(self, "currentcol", -1) < len(self.model.df.columns):
                columns = [self.currentcol]
            if columns:
                if isinstance(ascending, (list, tuple)):
                    directions = list(ascending)
                else:
                    directions = [ascending] * len(columns)
                callback(tuple(columns), tuple(bool(value) for value in directions))
                return
        return Table.sortTable(self, columnIndex=columnIndex, ascending=ascending, index=index)

    def resized(self, event=None):
        """Ignore resize events that arrive after this table was destroyed.

        ``pandastable.Table.show`` binds ``self.resized`` to the parent
        frame's ``<Configure>`` event.  ODE intentionally reuses some of those
        parent frames while replacing the child table.  Without this guard a
        later pane resize can call ``redrawVisible`` on the old canvas and
        raise ``TclError: invalid command name``.
        """
        if getattr(self, "_ode_destroying", False):
            return
        if not _widget_exists(self):
            return
        if not _widget_exists(getattr(self, "parentframe", None)):
            return

        try:
            return Table.resized(self, event)
        except tk.TclError as exc:
            # A Configure event may already be queued while a tab/table is
            # being torn down.  Teardown races are harmless; unrelated Tcl
            # errors should still surface normally.
            if _stale_widget_error(exc):
                return
            raise

    def destroy(self):
        """Mark explicit table destruction before Tk removes the command."""
        self._ode_destroying = True
        try:
            return Table.destroy(self)
        except tk.TclError as exc:
            if _stale_widget_error(exc):
                return
            raise

    def handle_double_click(self, event):
        self.root = root

        row = self.get_row_clicked(event)
        col = self.get_col_clicked(event)
        if row is None or col is None:
            return
        if not (0 <= row < self.rows and 0 <= col < self.cols):
            return

        try:
            column_name = str(self.model.df.columns[col])
            raw_value = self.model.df.iloc[row, col]
        except Exception:
            return

        raw_text = '' if raw_value is None else str(raw_value)
        preview = raw_text.lstrip()[:512]
        is_hex_dump = (
            column_name.strip().upper() == 'RAW_REMAINDER_HEX'
            or (
                preview.startswith('Offset(h)')
                and 'Decoded text' in preview
            )
        )

        if is_hex_dump:
            self.cell = raw_text

            # Imported/legacy values may contain literal backslash-n row
            # separators. Normalize only hexdump row boundaries so decoded
            # text containing a backslash is otherwise left untouched.
            if '\\n' in self.cell and '\n' not in self.cell:
                self.cell = re.sub(
                    r'\\n(?=[0-9A-Fa-f]{8}(?:\s|$))',
                    '\n',
                    self.cell,
                )
        else:
            # Preserve the existing PandasTable presentation for ordinary
            # cells. RAW_REMAINDER_HEX deliberately bypasses to_string()
            # because Pandas escapes embedded newlines there.
            self.data = self.getSelectedDataFrame()
            self.cell = self.data.to_string(
                header=False,
                index=False,
                float_format=lambda x: '%.0f' % x,
            )

        self._cell_is_hex_dump = is_hex_dump
        self.size = tk.StringVar()

        self.win = tk.Toplevel(self.root)
        if is_hex_dump:
            self.win.geometry('1120x540')
            self.win.minsize(850, 400)
            self.win.title('Cell contents - RAW_REMAINDER_HEX')
        else:
            self.win.geometry('800x450')
            self.win.minsize(800, 450)
            self.win.title('Cell contents')

        self.win.iconbitmap(application_path + '/Images/titles/windows_tile.ico')
        self.win.grid_rowconfigure(0, weight=1)
        self.win.grid_columnconfigure(0, weight=1)

        self.ccFrame = ttk.Frame(self.win, padding=5)
        self.ccFrame.grid_rowconfigure(0, weight=1)
        self.ccFrame.grid_columnconfigure(0, weight=1)

        self.scrollb = ttk.Scrollbar(self.ccFrame, orient='vertical')
        self.scrollbx = ttk.Scrollbar(self.ccFrame, orient='horizontal')

        if is_hex_dump:
            try:
                base_size = tkFont.Font(font=default_font).actual()['size']
            except Exception:
                base_size = tkFont.nametofont('TkDefaultFont').actual()['size']

            fixed = tkFont.nametofont('TkFixedFont').actual()
            self.font = {
                'family': fixed['family'],
                'size': base_size,
            }
            viewer_font = (self.font['family'], self.font['size'])
        else:
            self.font = tkFont.Font(font=default_font).actual()
            viewer_font = default_font

        self.size.set(self.font['size'])

        theme_options = get_ttk_theme_options()
        viewer_bg = theme_options['cellbackgr']
        viewer_fg = theme_options['textcolor']

        self.cc = tk.Text(
            self.ccFrame,
            font=viewer_font,
            undo=False,
            wrap=tk.NONE if is_hex_dump else tk.WORD,
            yscrollcommand=self.scrollb.set,
            xscrollcommand=self.scrollbx.set,
            background=viewer_bg,
            foreground=viewer_fg,
            insertbackground=viewer_fg,
            selectbackground=theme_options['rowselectedcolor'],
            relief='flat',
            padx=6,
            pady=6,
        )

        self.cc.insert(tk.END, self.cell)
        self.cc.config(state='disable')
        self.scrollb.config(command=self.cc.yview)
        self.scrollbx.config(command=self.cc.xview)

        self.fFrame = ttk.Frame(self.ccFrame)
        self.fLabel = ttk.Label(self.fFrame, text='Font size')
        self.fsize = tk.Spinbox(
            self.fFrame,
            from_=2,
            to=50,
            width=4,
            bd=0,
            state='readonly',
            justify=tk.RIGHT,
            textvariable=self.size,
            command=self.change_size,
        )

        self.ccFrame.grid(row=0, column=0, sticky='nsew')
        self.cc.grid(row=0, column=0, sticky='nsew')
        self.scrollb.grid(row=0, column=1, sticky='ns')

        if is_hex_dump:
            self.scrollbx.grid(row=1, column=0, sticky='ew')
            footer_row = 2
        else:
            footer_row = 1

        self.fFrame.grid(row=footer_row, column=0, columnspan=2)
        self.fLabel.grid(row=0, column=0, pady=(5, 0), padx=(0, 5))
        self.fsize.grid(row=0, column=1, pady=(5, 0))

        self.size.trace_add('write', self.change_size)
        self.win.update_idletasks()

        x = self.root.winfo_x()
        qw = self.win.winfo_width()
        y = self.root.winfo_y()
        qh = self.win.winfo_height()
        w = self.root.winfo_width()
        h = self.root.winfo_height()
        self.win.geometry(
            '+%d+%d' % (
                x + w/2 - qw/2,
                y + h/2 - qh/2,
            )
        )
        return

    def change_size(self, *args):
        try:
            size = int(self.fsize.get())
        except (TypeError, ValueError, tk.TclError):
            return
        self.cc.config(font=(self.font['family'], size))

    def _copy_text(self, text):
        """Copy text through Tk without requiring an external clipboard helper."""
        self.clipboard_clear()
        self.clipboard_append(text)

    def _copy_cell(self, row, col):
        value = self.model.df.iloc[row, col]
        self._copy_text("" if value is None else str(value))

    def _copy_row(self, row):
        frame = self.model.df.iloc[[row]]
        self._copy_text(frame.to_csv(sep="\t", index=False).rstrip("\r\n"))

    def _copy_selection(self):
        rows = list(self.multiplerowlist) or [self.currentrow]
        cols = list(self.multiplecollist) or [self.currentcol]
        frame = self.model.df.iloc[rows, cols]
        self._copy_text(frame.to_csv(sep="\t", index=False).rstrip("\r\n"))

    def handle_right_click(self, event):
        """Show a safe context menu for read-only evidence tables.

        PandasTable's stock popup contains destructive spreadsheet actions
        (Paste, Clear Data, Fill Down, etc.).  ODE tables are evidence views,
        so read-only tables get copy/export actions only.  Editable tables, if
        any are introduced elsewhere, retain PandasTable's native menu.
        """
        if not getattr(self, "enable_menus", True):
            return "break"

        if getattr(self, "editable", False):
            return Table.handle_right_click(self, event)

        row = self.get_row_clicked(event)
        col = self.get_col_clicked(event)
        if row is None or col is None:
            return "break"
        if not (0 <= row < self.rows and 0 <= col < self.cols):
            return "break"

        # Preserve an existing multi-cell selection when right-clicking inside
        # it; otherwise make the clicked cell the active selection first.
        selected_rows = list(self.multiplerowlist)
        selected_cols = list(self.multiplecollist)
        inside_selection = row in selected_rows and col in selected_cols
        if not inside_selection:
            self.clearSelected()
            self.allrows = False
            self.setSelectedRow(row)
            self.setSelectedCol(col)
            self.currentrow = row
            self.currentcol = col
            self.drawSelectedRect(row, col)
            self.drawSelectedRow()

        menu = tk.Menu(self, tearoff=0)
        menu.add_command(label="Copy Cell", command=lambda: self._copy_cell(row, col))
        menu.add_command(label="Copy Row", command=lambda: self._copy_row(row))
        menu.add_command(label="Copy Selected", command=self._copy_selection)
        menu.add_separator()
        menu.add_command(label="Select All", command=self.selectAll)
        menu.add_command(label="Export...", command=self.doExport)

        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            try:
                menu.grab_release()
            except tk.TclError:
                pass
        self.rightmenu = menu
        return "break"


class MyTableModel(TableModel):
    """Custom table model with an optional display-only text length cap."""
    def __init__(self, dataframe=None, display_max_chars=None, **kwargs):
        self.display_max_chars = display_max_chars
        TableModel.__init__(self, dataframe, **kwargs)
        return

    def getValueAt(self, row, col):
        value = TableModel.getValueAt(self, row, col)
        limit = self.display_max_chars
        if limit and isinstance(value, str) and len(value) > limit:
            return value[: max(1, int(limit) - 1)] + "…"
        return value

    def getlongestEntry(self, colindex, n=500):
        """Get the longest string in the column for determining width. Just uses the first
         n rows for speed"""

        df = self.df
        col = df.columns[colindex]
        try:
            if df.dtypes[col] == 'float64':
                c = df[col].iloc[:n].round(3)
            else:
                c = df[col].iloc[:n]
        except Exception:
            return 1
        longest = c.astype('object').astype('str').str.len().max()
        if np.isnan(longest):
            return 1
        return longest
