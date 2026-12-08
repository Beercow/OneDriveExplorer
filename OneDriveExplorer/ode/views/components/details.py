
import logging
from datetime import datetime
import tkinter.font as tkFont
import tkinter as tk
from tkinter import ttk


class DetailsFrame(ttk.Frame):
    def __init__(self, master, style, label_separator, highlightable_textbox, font_getter, *args, **kwargs):
        super().__init__(master, *args, **kwargs)

        self.style = style
        self.LabelSeparator = label_separator
        self.HighlightableTextBox = highlightable_textbox
        self.font_getter = font_getter
        self.header_labels = []
        self.key_labels = []
        self.value_labels = []
        self.header_frames = []
        self.notebook = ttk.Notebook(self)
        self.notebook.grid(row=0, column=0, sticky="nsew")

        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)

        self.text_boxes = []
        self.frames = []
        self.treeviews = []
        self.current_bg = self.style.lookup(
            "Treeview", "background"
        )
        self.current_fg = self.style.lookup(
            "Treeview", "foreground"
        ) or "black"
        self._configure_metadata_styles(self.current_bg, self.current_fg)


    def _configure_metadata_styles(self, bg, fg):
        """Update shared metadata label styles once per theme change."""
        selected_bg = self.style.lookup(
            "Treeview", "background", state=("selected",)
        )
        if not selected_bg:
            selected_bg = bg

        selected_fg = self.style.lookup(
            "Treeview", "foreground", state=("selected",)
        ) or fg

        self.style.configure(
            "Metadata.TLabel",
            background=bg,
            foreground=fg,
        )
        self.style.configure(
            "MetadataHover.TLabel",
            background=selected_bg,
            foreground=selected_fg,
        )

    def tab_count(self):
        """Returns the number of tabs in the notebook."""
        return len(self.notebook.tabs())

    def add_tab(self, tab_name):
        """Adds a new tab and returns its frame."""
        frame = ttk.Frame(self.notebook)
        self.notebook.add(frame, text=tab_name)
        frame.grid_rowconfigure(0, weight=1)
        frame.grid_columnconfigure(0, weight=1)
        return frame

    def delete_tab(self, index):
        """Delete a tab and destroy its widget tree.

        ``ttk.Notebook.forget`` only removes the page from the notebook; the
        widget and all of its children remain alive.  Details tabs are rebuilt
        frequently as the selection changes, so forgotten pages accumulated
        stale Metadata/OCR widgets that continued to participate in font/theme
        refreshes.
        """
        if not (0 <= index < self.notebook.index("end")):
            return

        tab_id = self.notebook.tabs()[index]
        try:
            page = self.notebook.nametowidget(tab_id)
        except (KeyError, tk.TclError):
            page = None

        self.notebook.forget(tab_id)
        if page is not None:
            try:
                page.destroy()
            except tk.TclError:
                pass

        self._prune_widget_registries()

    def add_textbox(self, tab):
        """Adds a text box with a scrollbar to a tab."""
        text_box = tk.Text(tab)
        text_box_scroll = ttk.Scrollbar(
            tab, orient="vertical", command=text_box.yview
        )
        text_box.configure(yscrollcommand=text_box_scroll.set)
        text_box.tag_configure("red", foreground="red")
        text_box.grid(row=0, column=0, sticky="nsew")
        text_box_scroll.grid(row=0, column=1, sticky="ns")

        tab.grid_rowconfigure(0, weight=1)
        tab.grid_columnconfigure(0, weight=1)

        self.text_boxes.append(text_box)
        return text_box

    def add_treeview(self, tab, columns=("Column1", "Column2")):
        """Adds a ttk.Treeview with a scrollbar to a tab."""
        frame = ttk.Frame(tab)
        frame.grid(row=0, column=0, sticky="nsew")

        tab.grid_rowconfigure(0, weight=1)
        tab.grid_columnconfigure(0, weight=1)

        tree = ttk.Treeview(
            frame, columns=columns, show="headings"
        )

        vsb = ttk.Scrollbar(
            frame, orient="vertical", command=tree.yview
        )
        tree.configure(yscrollcommand=vsb.set)

        hsb = ttk.Scrollbar(
            frame, orient="horizontal", command=tree.xview
        )
        tree.configure(xscrollcommand=hsb.set)

        for col in columns:
            tree.heading(col, text=col)
            tree.column(col, width=100, anchor="center")

        tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")

        frame.grid_rowconfigure(0, weight=1)
        frame.grid_columnconfigure(0, weight=1)

        self.treeviews.append(tree)
        return tree

    def add_frame(self, tab):
        """Adds an embedded frame to a tab."""
        text_box = tk.Text(tab)
        text_box_scroll = ttk.Scrollbar(
            tab, orient="vertical", command=text_box.yview
        )
        text_box.configure(yscrollcommand=text_box_scroll.set)

        frame = tk.Frame(text_box)
        frame.configure(
            bg=self.current_bg, padx=10, pady=10
        )

        text_box.window_create("1.0", window=frame)
        text_box.grid(row=0, column=0, sticky="nsew")
        text_box_scroll.grid(row=0, column=1, sticky="ns")

        tab.grid_rowconfigure(0, weight=1)
        tab.grid_columnconfigure(0, weight=1)

        text_box.configure(
            background=self.current_bg,
            relief="flat",
            undo=False,
            spacing3=3,
            width=50,
            state="disable",
        )

        self.frames.append(frame)
        self.text_boxes.append(text_box)
        return frame

    def _widget_exists(self, widget):
        try:
            return bool(widget.winfo_exists())
        except (AttributeError, tk.TclError):
            return False

    def _prune_widget_registries(self):
        """Drop references to widgets that belonged to destroyed detail tabs."""
        self.text_boxes = [widget for widget in self.text_boxes if self._widget_exists(widget)]
        self.frames = [widget for widget in self.frames if self._widget_exists(widget)]
        self.treeviews = [widget for widget in self.treeviews if self._widget_exists(widget)]
        self.header_frames = [
            (frame, label) for frame, label in self.header_frames
            if self._widget_exists(frame) and self._widget_exists(label)
        ]
        self.header_labels = [
            widget for widget in self.header_labels
            if self._widget_exists(getattr(widget, "label", None))
        ]
        self.key_labels = [
            widget for widget in self.key_labels
            if self._widget_exists(getattr(widget, "label", None))
        ]
        self.value_labels = [
            widget for widget in self.value_labels
            if self._widget_exists(getattr(widget, "label", None))
        ]

    def refresh_theme(self, bg=None, fg=None):
        """Refresh only the live Details widgets already tracked by the frame.

        Avoid recursively walking the complete widget tree during a theme
        switch.  Large Metadata/MetadataJSON tabs can contain thousands of
        labels; traversing and reconfiguring every child multiple times was
        the main source of theme-change stalls.
        """
        bg = bg or self.style.lookup('Treeview', 'background')
        fg = fg or self.style.lookup('Treeview', 'foreground') or 'black'
        self.current_bg = bg
        self.current_fg = fg
        self._configure_metadata_styles(bg, fg)
        self._prune_widget_registries()

        for text_box in self.text_boxes:
            try:
                text_box.configure(
                    background=bg,
                    foreground=fg,
                    insertbackground=fg,
                )
            except tk.TclError:
                pass

        for frame in self.frames:
            try:
                frame.configure(background=bg)
            except tk.TclError:
                pass

        for header_label in self.header_labels:
            try:
                header_label.update_theme()
            except (AttributeError, tk.TclError):
                pass

        # Metadata key/value labels use shared ttk styles. Updating those two
        # styles above refreshes every live label without reconfiguring
        # thousands of widgets one by one.

        for frame, label in self.header_frames:
            try:
                frame.configure(background=bg)
                label.configure(background=bg, foreground=fg)
            except tk.TclError:
                pass

    def update_textbox_theme(self, bg, fg):
        """Compatibility wrapper for the unified live theme refresh."""
        self.refresh_theme(bg, fg)

    def get_resourceID(self, df_result):
        self.header_labels = []
        self.key_labels = []
        self.value_labels = []
        self.header_frames = []
        row_num = 0
        for key, value in df_result.items():
            if key == 'graphMetadataJSON':
                self.get_graphMetadataJSON(value)
                continue
            if key == 'filePolicies':
                self.get_filePolicies(value)
                continue
            if key == 'MediaServiceOCR':
                self.get_ocr(value)
                continue
            if key == 'SharedWithDetails':
                self.get_shared_with(value)
                continue
            try:
                self.add_label_to_frame(self.meta_frame, key, value, row_num)
                row_num += 1
            except Exception:
                pass

    def get_graphMetadataJSON(self, value):
        if not value:
            return

        tab3 = self.add_tab('MetadataJSON')
        self.json_frame = self.add_frame(tab3)
        row_num = 0

        for k, v in value.items():
            if isinstance(v, dict):
                header_label = self.LabelSeparator(self.json_frame, text=f"{k}", width=15)
                header_label.grid(row=row_num, column=0, columnspan=2, sticky="ew")
                row_num += 1
                self.header_labels.append(header_label)

                for a, b in v.items():
                    key_label = self.HighlightableTextBox(self.json_frame, text=f"{a}:", font=self.font_getter(), wraplength='165p')
                    key_label.label.grid(row=row_num, column=0, padx=(0, 2), pady=(0, 5), sticky="nw")
                    self.key_labels.append(key_label)

                    value_label = self.HighlightableTextBox(self.json_frame, text=str(b), font=self.font_getter(), wraplength='165p')
                    value_label.label.grid(row=row_num, column=1, padx=(2, 0), pady=(0, 5), sticky="w")
                    self.value_labels.append(value_label)

                    row_num += 1

            else:
                logging.error(f'Issue parsing graphMetadataJSON. {type(v)} {k}:{v}')

    def get_filePolicies(self, value):
        if not value:
            return

        tab4 = self.add_tab('filePolicies')
        policy_frame = self.add_frame(tab4)

        row_num = 0

        for k, v in value.items():
            if isinstance(v, list):
                self.add_list_to_frame(policy_frame, k, v, row_num)
            else:
                self.add_label_to_frame(policy_frame, k, v, row_num)
            row_num += 1

        return policy_frame

    def get_ocr(self, value):
        if not value:
            return
        tab5 = self.add_tab('OCR_Data')
        self.ocr_frame = self.add_textbox(tab5)
        self.ocr_frame.insert(tk.END, f'{value}')
        self.ocr_frame.configure(font=self.font_getter(), background=self.current_bg, foreground=self.style.lookup("Treeview", "foreground"), relief='flat', undo=False, spacing3=3, width=50, padx=10, pady=10, state='disable')

        return self.ocr_frame

    def get_shared_with(self, value):
        if not value:
            return
        formatted_data = [
            (k.split("|")[-1], self.convert_timestamp(v["DateTime"]), v["LoginName"])
            for k, v in value.items()
        ]

        tab6 = self.add_tab('SharedWith')

        self.tree = self.add_treeview(tab6, columns=("Shared with", "Date", "Shared by"))
        self.tree.heading("Shared with", text="Shared with")
        self.tree.heading("Date", text="Date")
        self.tree.heading("Shared by", text="Shared by")

        for row in formatted_data:
            self.tree.insert("", tk.END, values=row)

        self.autosize_and_expand(self.tree)

        return self.tree

    def convert_timestamp(self, sp_timestamp):
        timestamp = int(sp_timestamp.strip("/Date()")) // 1000  # Convert to seconds
        return datetime.utcfromtimestamp(timestamp).strftime('%Y-%m-%d %H:%M:%S')

    def autosize_and_expand(self, tree):
        for col in tree["columns"]:
            tree.column(col, width=tkFont.Font().measure(col), stretch=True)

            max_width = 100  # Minimum width
            for item in tree.get_children():
                text = tree.item(item, "values")[tree["columns"].index(col)]
                max_width = max(max_width, tkFont.Font().measure(text) + 10)

            tree.column(col, width=max_width, minwidth=max_width)

    def add_list_to_frame(self, parent_frame, label_text, items, row_num):
        header_label = self.LabelSeparator(parent_frame, text=label_text, width=15)
        header_label.grid(row=row_num, column=0, columnspan=2, sticky="ew")
        self.header_labels.append(header_label)
        row_num += 1

        for item in items:
            if isinstance(item, dict):
                self.add_dict_to_frame(parent_frame, item, row_num)
                row_num += 1
            else:
                self.add_label_to_frame(parent_frame, '', item, row_num)
                row_num += 1

    def add_dict_to_frame(self, parent_frame, dictionary, row_num):
        for key, value in dictionary.items():
            if isinstance(value, dict):
                self.header_frame_label = ttk.Label(parent_frame, text=f"{key}", font=self.font_getter(), background=self.current_bg)
                self.header_frame = tk.LabelFrame(parent_frame, labelwidget=self.header_frame_label, padx=5, labelanchor="nw", bg=self.current_bg)
                self.header_frame.grid(row=row_num, column=0, columnspan=2, sticky="ew")
                row_num += 1
                frow_num = 0
                for k, v in value.items():
                    self.add_label_to_frame(self.header_frame, k, v, frow_num)
                    frow_num += 1

                self.header_frames.append((self.header_frame, self.header_frame_label))

            else:
                self.add_label_to_frame(parent_frame, key, value, row_num)
                row_num += 1

    def add_label_to_frame(self, parent_frame, key, value, row_num):
        key_label = self.HighlightableTextBox(parent_frame, text=f"{key}:", font=self.font_getter(), wraplength='165p')
        key_label.label.grid(row=row_num, column=0, padx=(0, 2), pady=(0, 5), sticky="nw")
        self.key_labels.append(key_label)

        value_label = self.HighlightableTextBox(parent_frame, text=str(value), font=self.font_getter(), wraplength='165p')
        value_label.label.grid(row=row_num, column=1, padx=(2, 0), pady=(0, 5), sticky="w")
        self.value_labels.append(value_label)

    def update_theme(self):
        self.refresh_theme()

    def update_header_labels_theme(self):
        self._prune_widget_registries()
        for header_label in self.header_labels:
            header_label.update_theme()
        for key_label in self.key_labels:
            key_label.clear_highlight()
        for value_label in self.value_labels:
            value_label.clear_highlight()

    def update_font(self):
        """Apply the selected font to every existing details tab in place."""
        font = self.font_getter()

        # Metadata, OCR, policy, and other tabs contain text widgets and
        # embedded labels. Include inactive notebook pages as well.
        def update_widgets(parent):
            for child in parent.winfo_children():
                if isinstance(child, (tk.Text, tk.Label, ttk.Label)):
                    try:
                        child.configure(font=font)
                    except tk.TclError:
                        pass
                update_widgets(child)

        update_widgets(self)

        # Custom header widgets may manage their own fonts internally.
        for header_label in self.header_labels:
            try:
                if header_label.winfo_exists():
                    header_label.update_font()
            except (AttributeError, tk.TclError):
                pass
