"""Primary File Usage / FileUsageSync panel."""

import tkinter as tk
from tkinter import ttk

from .widgets import EmailHeaderFrame, MeetingHeaderFrame, SPHeaderFrame, TreeViewWidget

from .builders import FileUsageBuilderMixin
from .data import FileUsageDataMixin
from .selection import FileUsageSelectionMixin
from .theme import FileUsageThemeMixin
from .visibility import FileUsageVisibilityMixin


class FileUsageFrame(
    FileUsageBuilderMixin,
    FileUsageDataMixin,
    FileUsageSelectionMixin,
    FileUsageVisibilityMixin,
    FileUsageThemeMixin,
    ttk.Frame,
):
    def __init__(self, master, data=None, email_data=None, *args, **kwargs):
        super().__init__(master, *args, **kwargs)
        self.style = ttk.Style()
        self.bg = self.style.lookup('TFrame', 'background')
        self.bgf = self.style.lookup('TLabel', 'background')
        self.fg = self.style.lookup('TLabel', 'foreground')
        if not self.fg:
            self.fg = 'black'

        self.data = None
        self.email_data = None
        self.tree_data = {}

        # Profile management
        self.profiles = {}
        self.profile_counter = 0
        self.current_profile = None

        self.available_content = {
            "email": False,
            "meeting": False,
            "event": False,
            "chat": False,
            "notes": False,
            "sharepoint": False,
        }

        # Track the currently displayed FileUsageSync category so delayed
        # Treeview selection events cannot repopulate panes from a view that
        # is no longer active.
        self.current_view = None

        # Profile selector
        self.profile_frame = ttk.Frame(self)

        self.profile_label = ttk.Label(
            self.profile_frame,
            text="Profile:"
        )

        self.profile_combo = ttk.Combobox(
            self.profile_frame,
            state="readonly",
            width=30
        )

        self.profile_label.pack(side="left", padx=(5, 5), pady=5)
        self.profile_combo.pack(side="left", padx=(0, 5), pady=5)

        self.profile_combo.bind(
            "<<ComboboxSelected>>",
            self.on_profile_selected
        )

        self.profile_separator = ttk.Separator(
            self,
            orient="horizontal"
        )

        # Create a paned window
        self.paned_window = tk.PanedWindow(self, orient="horizontal")
        self.paned_window.config(background=self.bg, sashwidth=6)

        # Keep all primary FileUsage panes under one geometry manager.  The
        # Participants pane used to be gridded beside this PanedWindow while
        # the other two panes were managed by the PanedWindow itself.  Mixing
        # those two layouts made the Participants pane sensitive to resize and
        # view-switch timing.
        self.left_pane = ttk.Frame(self.paned_window, padding=5, relief="flat")
        self.middle_pane = ttk.Frame(self.paned_window, padding=5, relief="flat")
        self.right_pane = ttk.Frame(self.paned_window, padding=5, relief="flat")
        self.bottom_pane = ttk.Frame(self, padding=5, relief="flat")

        # The Participants pane is added/removed by
        # _set_participants_pane_visible().
        self.paned_window.add(self.left_pane, minsize=200, width=400, stretch="never")
        self.paned_window.add(self.middle_pane, minsize=250, stretch="always")

        # Grid placement
        self.profile_frame.grid(
            row=0,
            column=0,
            sticky="ew"
        )

        self.profile_separator.grid(
            row=1,
            column=0,
            sticky="ew",
            padx=5
        )

        self.paned_window.grid(
            row=2,
            column=0,
            sticky="nsew"
        )

        self.bottom_pane.grid(
            row=3,
            column=0,
            sticky="se"
        )

        # Configure grid expansion
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=0)  # Profile
        self.rowconfigure(1, weight=0)  # Separator
        self.rowconfigure(2, weight=1)  # Main content
        self.rowconfigure(3, weight=0)  # Bottom
        self.middle_pane.grid_columnconfigure(0, weight=1)
        self.middle_pane.grid_rowconfigure(0, weight=1)

        # Initialize UI components
        self.create_meetings_list()
        self.create_events_list()
        self.create_emails_list()
        self.create_chats_list()
        self.create_notes_list()
        self.create_details_view()
        self.create_sp_list()

        self.make_treeview_sortable(self.meetings_tree)
        self.make_treeview_sortable(self.events_tree)
        self.make_treeview_sortable(self.emails_tree)
        self.make_treeview_sortable(self.chats_tree)
        self.make_treeview_sortable(self.notes_tree)
        self.make_treeview_sortable(self.files_tree)

        self.email_header = EmailHeaderFrame(self.middle_pane)
        self.meeting_header = MeetingHeaderFrame(self.middle_pane)
        self.sp_header = SPHeaderFrame(self.middle_pane)
        self.sp_header.config(background=self.bg, sashwidth=6)
        self.sp_header.tree_frame.config(background=self.bg)
        self.file_treeview = TreeViewWidget(self.middle_pane)
        self.file_treeview.tree.bind("<<TreeviewSelect>>", self.file_treeview.disable_selection)

    def clear_details_tree(self):
        """Clear all items from the details treeview."""
        self.details_tree.delete(*self.details_tree.get_children())

    def make_treeview_sortable(self, tree):
        """Make all Treeview columns sortable."""

        tree._original_headings = {}

        for column in tree["columns"]:
            text = tree.heading(column)["text"]

            tree._original_headings[column] = text

            tree.heading(
                column,
                text=text,
                command=lambda c=column: self.sort_treeview(tree, c)
            )

    def sort_treeview(self, tree, column, reverse=False):
        """Sort a Treeview column and display a sort indicator."""

        items = []

        for item in tree.get_children(""):
            value = tree.set(item, column)

            try:
                sort_value = float(value.replace(",", ""))
                value_type = 0
            except (ValueError, AttributeError):
                sort_value = str(value).lower()
                value_type = 1

            items.append(
                (value_type, sort_value, item)
            )

        items.sort(
            key=lambda x: (x[0], x[1]),
            reverse=reverse
        )

        # Reorder Treeview
        for index, (_, _, item) in enumerate(items):
            tree.move(item, "", index)

        # Update heading indicators
        for col in tree["columns"]:

            heading_text = tree._original_headings[col]

            if col == column:
                indicator = "▼" if reverse else "▲"
                heading_text = f"{heading_text} {indicator}"

            tree.heading(
                col,
                text=heading_text,
                command=lambda c=col: self.sort_treeview(
                    tree,
                    c,
                    not reverse if c == column else False
                )
            )
