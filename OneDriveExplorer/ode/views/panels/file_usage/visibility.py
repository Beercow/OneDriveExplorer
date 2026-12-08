"""FileUsageVisibility behavior for the File Usage panel."""


class FileUsageVisibilityMixin:
    PARTICIPANT_VIEWS = frozenset({"meeting", "event", "chat", "notes"})
    PARTICIPANTS_PANE_WIDTH = 300

    def _participants_pane_is_visible(self):
        """Return True when the Participants pane is managed by the PanedWindow."""
        try:
            panes = {str(pane) for pane in self.paned_window.panes()}
            return str(self.right_pane) in panes
        except Exception:
            return False

    def _set_participants_pane_visible(self, visible):
        """Show/hide Participants at a stable width in the shared PanedWindow."""
        is_visible = self._participants_pane_is_visible()
        if visible:
            if not is_visible:
                self.paned_window.add(
                    self.right_pane,
                    minsize=self.PARTICIPANTS_PANE_WIDTH,
                    width=self.PARTICIPANTS_PANE_WIDTH,
                    stretch="never",
                )
            else:
                # Reassert the width whenever the view is shown again.  This
                # keeps Participants consistent even if a sash was previously
                # moved by the user or by an earlier layout transition.
                self.paned_window.paneconfigure(
                    self.right_pane,
                    minsize=self.PARTICIPANTS_PANE_WIDTH,
                    width=self.PARTICIPANTS_PANE_WIDTH,
                    stretch="never",
                )
        elif is_visible:
            self.paned_window.forget(self.right_pane)

    def _reset_participants_tree(self, *, show_heading=False):
        """Clear participant rows and restore compact participant column widths."""
        self.clear_details_tree()
        self.reset_participants_column_widths()
        if show_heading:
            self.details_tree.insert("", "end", values=("", "Participants:"))

    def _refresh_visible_selection(self, tree, view):
        """Rehydrate a retained Treeview selection after switching views.

        Tk does not emit <<TreeviewSelect>> merely because a previously hidden
        Treeview is packed again.  Without this explicit refresh, returning to
        Meeting/Event/Chat/Notes could leave the Participants pane blank even
        though the selected row still existed.
        """
        try:
            selected = tree.selection()
        except Exception:
            selected = ()
        if not selected:
            return

        if view == "email":
            self.display_email_header(None)
        elif view == "meeting":
            self.display_meeting_header(None)
            self.on_item_select(tree)
        elif view == "event":
            self.display_event_header(None)
            self.on_item_select(tree)
        elif view in {"chat", "notes"}:
            self.on_item_select(tree)
        elif view == "sharepoint":
            self.on_sp_select(None)

    def show_list(
        self,
        tree,
        scroll,
        panes=("middle",),
        show_header=False,
        *,
        view=None,
        show_participants=False,
    ):
        """Show one FileUsageSync category with deterministic pane state."""
        self.current_view = view

        # Remove secondary panes before rebuilding their order.
        try:
            self.paned_window.forget(self.middle_pane)
        except Exception:
            pass
        self._set_participants_pane_visible(False)

        self.meeting_header.clear_meeting()
        self.email_header.clear_email()

        if "middle" in panes:
            self.paned_window.add(self.middle_pane, minsize=250, stretch="always")

        self._set_participants_pane_visible(show_participants)

        tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")

        self._reset_participants_tree(show_heading=show_participants)
        self.file_treeview.clear()

        if show_header == "email":
            self.file_treeview.pack_forget()
            self.meeting_header.pack_forget()
            self.sp_header.pack_forget()
            self.email_header.pack(side="top", fill="both", expand=False)
            self.file_treeview.pack(side="top", fill="both", expand=True)
        elif show_header == "meeting":
            self.file_treeview.pack_forget()
            self.email_header.pack_forget()
            self.sp_header.pack_forget()
            self.meeting_header.pack(side="top", fill="x", expand=False)
            self.file_treeview.pack(side="top", fill="both", expand=True)
        elif show_header == "sp":
            self.file_treeview.pack_forget()
            self.meeting_header.pack_forget()
            self.email_header.pack_forget()
            self.sp_header.pack(side="top", fill="both", expand=True)
        else:
            self.email_header.pack_forget()
            self.meeting_header.pack_forget()
            self.sp_header.pack_forget()
            self.file_treeview.pack(fill="both", expand=True)

        all_trees = [
            (self.meetings_tree, self.meetings_scroll),
            (self.events_tree, self.events_scroll),
            (self.emails_tree, self.emails_scroll),
            (self.chats_tree, self.chats_scroll),
            (self.notes_tree, self.notes_scroll),
            (self.files_tree, self.files_scroll),
        ]

        for other_tree, other_scroll in all_trees:
            if other_tree != tree:
                other_tree.pack_forget()
                other_scroll.pack_forget()

        # If this Treeview already had a selection before it was hidden, Tk
        # will not generate a new selection event just because it is visible
        # again.  Populate all dependent panes synchronously.
        self._refresh_visible_selection(tree, view)

    def show_meetings_list(self):
        self.show_list(
            self.meetings_tree,
            self.meetings_scroll,
            panes=("middle",),
            show_header="meeting",
            view="meeting",
            show_participants=True,
        )

    def show_events_list(self):
        self.show_list(
            self.events_tree,
            self.events_scroll,
            panes=("middle",),
            show_header="meeting",
            view="event",
            show_participants=True,
        )

    def show_emails_list(self):
        self.show_list(
            self.emails_tree,
            self.emails_scroll,
            panes=("middle",),
            show_header="email",
            view="email",
            show_participants=False,
        )

    def show_chats_list(self):
        self.show_list(
            self.chats_tree,
            self.chats_scroll,
            panes=("middle",),
            view="chat",
            show_participants=True,
        )

    def show_notes_list(self):
        self.show_list(
            self.notes_tree,
            self.notes_scroll,
            panes=("middle",),
            view="notes",
            show_participants=True,
        )

    def show_sp_list(self):
        self.show_list(
            self.files_tree,
            self.files_scroll,
            panes=("middle",),
            show_header="sp",
            view="sharepoint",
            show_participants=False,
        )
