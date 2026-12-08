"""FileUsageBuilder behavior for the File Usage panel."""

from tkinter import ttk, font

from .widgets import AutoScrollbar
class FileUsageBuilderMixin:
    def create_meetings_list(self):
        """Create the treeview for meetings (left pane)."""
        self.meetings_tree = ttk.Treeview(self.left_pane, columns=("MeetingSubject",), show="headings")
        self.meetings_tree.heading("MeetingSubject", text="Meeting Subject")
        self.meetings_tree.column("MeetingSubject", width=200)

        # Add scrollbar
        self.meetings_scroll = ttk.Scrollbar(self.left_pane, orient="vertical", command=self.meetings_tree.yview)
        self.meetings_tree.configure(yscrollcommand=self.meetings_scroll.set)

        # Pack the treeview and scrollbar
        self.meetings_tree.pack(side="left", fill="both", expand=True)
        self.meetings_scroll.pack(side="right", fill="y")

        # Bind selection event
        self.meetings_tree.bind("<<TreeviewSelect>>", lambda event: [self.display_meeting_header(event), self.on_item_select(self.meetings_tree)])

    def create_events_list(self):
        """Create the treeview for emails (left pane)."""
        self.events_tree = ttk.Treeview(self.left_pane, columns=("EventSubject",), show="headings")
        self.events_tree.heading("EventSubject", text="Event Subject")
        self.events_tree.column("EventSubject", width=200)

        # Add scrollbar
        self.events_scroll = ttk.Scrollbar(self.left_pane, orient="vertical", command=self.events_tree.yview)
        self.events_tree.configure(yscrollcommand=self.events_scroll.set)

        # Pack the treeview and scrollbar
        self.events_tree.pack(side="left", fill="both", expand=True)
        self.events_scroll.pack(side="right", fill="y")

        # Bind selection event
        self.events_tree.bind("<<TreeviewSelect>>", lambda event: [self.display_event_header(event), self.on_item_select(self.events_tree)])

    def create_emails_list(self):
        """Create the treeview for emails (left pane)."""
        style = ttk.Style()
        self.emails_tree = ttk.Treeview(self.left_pane, columns=("EmailSubject","Date",), show="headings", style='Email.Treeview')
        self.emails_tree.heading("EmailSubject", text="Email Subject")
        self.emails_tree.column("EmailSubject", minwidth=200, width=200)
        self.emails_tree.column("Date", minwidth=90, width=90, stretch=False, anchor="e")
        style.configure('Email.Treeview', rowheight=40)

        # Add scrollbar
        self.emails_scroll = ttk.Scrollbar(self.left_pane, orient="vertical", command=self.emails_tree.yview)
        self.emails_tree.configure(yscrollcommand=self.emails_scroll.set)

        # Pack the treeview and scrollbar
        self.emails_tree.pack(side="left", fill="both", expand=True)
        self.emails_scroll.pack(side="right", fill="y")

        # Bind selection event
        self.emails_tree.bind("<<TreeviewSelect>>", self.display_email_header)

    def create_chats_list(self):
        """Create the treeview for emails (left pane)."""
        self.chats_tree = ttk.Treeview(self.left_pane, columns=("ChatSubject",), show="headings")
        self.chats_tree.heading("ChatSubject", text="Chat Subject")
        self.chats_tree.column("ChatSubject", width=200)

        # Add scrollbar
        self.chats_scroll = ttk.Scrollbar(self.left_pane, orient="vertical", command=self.chats_tree.yview)
        self.chats_tree.configure(yscrollcommand=self.chats_scroll.set)

        # Pack the treeview and scrollbar
        self.chats_tree.pack(side="left", fill="both", expand=True)
        self.chats_scroll.pack(side="right", fill="y")

        # Bind selection event
        self.chats_tree.bind("<<TreeviewSelect>>", lambda event: self.on_item_select(self.chats_tree))

    def create_notes_list(self):
        """Create the treeview for emails (left pane)."""
        self.notes_tree = ttk.Treeview(self.left_pane, columns=("NoteSubject",), show="headings")
        self.notes_tree.heading("NoteSubject", text="Note Subject")
        self.notes_tree.column("NoteSubject", width=200)

        # Add scrollbar
        self.notes_scroll = ttk.Scrollbar(self.left_pane, orient="vertical", command=self.notes_tree.yview)
        self.notes_tree.configure(yscrollcommand=self.notes_scroll.set)

        # Pack the treeview and scrollbar
        self.notes_tree.pack(side="left", fill="both", expand=True)
        self.notes_scroll.pack(side="right", fill="y")

        # Bind selection event
        self.notes_tree.bind("<<TreeviewSelect>>", lambda event: self.on_item_select(self.notes_tree))

    def create_sp_list(self):
        """Create the treeview for emails (left pane)."""
        self.files_tree = ttk.Treeview(self.left_pane, show="tree")

        # Add scrollbar
        self.files_scroll = ttk.Scrollbar(self.left_pane, orient="vertical", command=self.files_tree.yview)
        self.files_tree.configure(yscrollcommand=self.files_scroll.set)

        # Pack the treeview and scrollbar
        self.files_tree.pack(side="left", fill="both", expand=True)
        self.files_scroll.pack(side="right", fill="y")

        # Bind selection event
        self.files_tree.bind("<<TreeviewSelect>>", self.on_sp_select)

    def create_details_view(self):
        """Create the Participants treeview in the fixed-width right pane."""
        self.sr = ttk.Separator(self.right_pane, orient="vertical")
        self.sr.pack(side="left", fill="y", padx=(0, 5))

        # Keep the two data columns but hide the Treeview heading row.  The
        # pane itself already represents Participants, so generic Field/Value
        # labels add visual noise without adding useful context.
        details_container = ttk.Frame(self.right_pane)
        details_container.pack(side="left", fill="both", expand=True)
        details_container.grid_rowconfigure(0, weight=1)
        details_container.grid_columnconfigure(0, weight=1)

        details_scroll = AutoScrollbar(details_container, orient="vertical")
        self.details_hscroll = AutoScrollbar(details_container, orient="horizontal")

        self.details_tree = ttk.Treeview(
            details_container,
            columns=("Field", "Value"),
            show="",
            yscrollcommand=details_scroll.set,
            xscrollcommand=self.details_hscroll.set,
        )
        self.details_tree.column("#0", width=0, stretch=False)
        self.details_tree.column("Field", minwidth=85, width=85, stretch=False, anchor="w")
        self.details_tree.column("Value", minwidth=185, width=185, stretch=False, anchor="w")

        details_scroll.config(command=self.details_tree.yview)
        self.details_hscroll.config(command=self.details_tree.xview)

        self.details_tree.grid(row=0, column=0, sticky="nsew")
        details_scroll.grid(row=0, column=1, sticky="ns")
        self.details_hscroll.grid(row=1, column=0, sticky="ew")

        self.details_tree.bind("<Button-1>", lambda e: "break")

    def reset_participants_column_widths(self):
        """Restore the compact default widths used by the Participants pane."""
        self.details_tree.column("Field", width=85)
        self.details_tree.column("Value", width=185)

    def fit_participants_column_widths(self, participants):
        """Size participant columns to content so x-scrolling can expose long names."""
        self.reset_participants_column_widths()
        if not participants:
            return

        tree_font = font.nametofont(ttk.Style().lookup("Treeview", "font"))
        field_width = 85
        value_width = 185
        for participant in participants:
            field_width = max(
                field_width,
                tree_font.measure(str(participant.get("Type", "N/A"))) + 16,
            )
            value_width = max(
                value_width,
                tree_font.measure(str(participant.get("DisplayName", "N/A"))) + 16,
            )

        self.details_tree.column("Field", width=field_width)
        self.details_tree.column("Value", width=value_width)
