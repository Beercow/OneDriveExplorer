"""FileUsageSelection behavior for the File Usage panel."""


class FileUsageSelectionMixin:
    _TREE_VIEW_NAMES = {
        "meetings_tree": "meeting",
        "events_tree": "event",
        "emails_tree": "email",
        "chats_tree": "chat",
        "notes_tree": "notes",
        "files_tree": "sharepoint",
    }

    def _view_name_for_tree(self, tree):
        for attribute, view_name in self._TREE_VIEW_NAMES.items():
            if getattr(self, attribute, None) is tree:
                return view_name
        return None

    def _get_fileusage_row(self, row_index):
        """Resolve a Treeview row id as a DataFrame label first, then position."""
        if self.data is None:
            return None

        try:
            if row_index in self.data.index:
                row = self.data.loc[row_index]
                # Duplicate labels return a DataFrame; use the first matching
                # row to preserve the historical one-row selection behavior.
                if hasattr(row, "iloc") and getattr(row, "ndim", 1) > 1:
                    row = row.iloc[0]
                return row
        except Exception:
            pass

        try:
            if 0 <= row_index < len(self.data):
                return self.data.iloc[row_index]
        except Exception:
            pass

        return None

    @staticmethod
    def _participants_from_instance(instance):
        if not isinstance(instance, dict):
            return []
        participants = instance.get("Participants", [])
        if not isinstance(participants, list):
            return []
        return [participant for participant in participants if isinstance(participant, dict)]

    def on_item_select(self, tree):
        """Populate file metadata and the Participants pane for the active view."""
        selected_item = tree.selection()
        if not selected_item or self.data is None:
            return

        selected_view = self._view_name_for_tree(tree)
        active_view = getattr(self, "current_view", None)

        # Tk can deliver a queued <<TreeviewSelect>> after the user has already
        # switched categories.  Ignore that stale callback instead of allowing
        # it to repopulate the shared Participants pane.
        if active_view is not None and selected_view != active_view:
            return

        try:
            row_index, instance_index = map(int, selected_item[0].rsplit("_", 1))
        except (TypeError, ValueError):
            return

        row = self._get_fileusage_row(row_index)
        if row is None:
            return

        instances = row.get("file.AllExtensions.SharingHistory.Instances", [])
        if not isinstance(instances, list):
            instances = []

        self.file_treeview.set_data(
            row.drop(
                "file.AllExtensions.SharingHistory.Instances",
                errors="ignore"
            )
        )

        if selected_view not in getattr(self, "PARTICIPANT_VIEWS", {"meeting", "event", "chat", "notes"}):
            return

        # Keep the pane visible for participant-bearing categories even when a
        # particular record has no participant rows.
        self._set_participants_pane_visible(True)
        self._reset_participants_tree(show_heading=True)

        if not (0 <= instance_index < len(instances)):
            return

        instance = instances[instance_index]
        participants = self._participants_from_instance(instance)
        self.fit_participants_column_widths(participants)
        for participant in participants:
            self.details_tree.insert("", "end", values=(
                participant.get("Type", "N/A"),
                participant.get("DisplayName", "N/A")
            ))

    def on_sp_select(self, event):
        """Populate the SharePoint file list for the selected container."""
        self.sp_header.clear_sp()
        self.sp_header.o_file_treeview.clear()
        selected_item = self.files_tree.selection()
        if not selected_item or self.data is None:
            return

        values = self.files_tree.item(selected_item, "values")
        text = self.files_tree.item(selected_item, "text")

        try:
            indexes = set(map(int, values[0].strip("{}").split(", ")))
            for idx in indexes:
                row = self._get_fileusage_row(idx)
                file_name = row.get("file.FileName") if row is not None else None
                self.sp_header.build_tree(text, file_name, idx)
        except Exception:
            self.sp_header.build_tree(text)

        self.sp_header.tree.bind("<<TreeviewSelect>>", self.on_teams_file_select)

    def on_teams_file_select(self, event):
        selected_item = self.sp_header.tree.selection()
        if not selected_item or self.data is None:
            return

        row_index = int(self.sp_header.tree.item(selected_item, "values")[1])
        row = self._get_fileusage_row(row_index)
        if row is None:
            return


        self.sp_header.o_file_treeview.set_data(
            row.drop(
                "file.AllExtensions.SharingHistory.Instances",
                errors="ignore"
            )
        )

    def display_email_header(self, event):
        """Update email header frame when an email is selected."""
        selected_item = self.emails_tree.selection()
        if not selected_item:
            return
        try:
            row_index, instance_index = map(int, selected_item[0].rsplit("_", 1))
        except (TypeError, ValueError):
            return

        row = self._get_fileusage_row(row_index)
        if row is None:
            return
        instances = row.get("file.AllExtensions.SharingHistory.Instances", [])
        if not isinstance(instances, list):
            instances = []

        self.file_treeview.set_data(
            row.drop(
                "file.AllExtensions.SharingHistory.Instances",
                errors="ignore"
            )
        )

        if 0 <= instance_index < len(instances):
            self.email_header.update_email(instances[instance_index], row)

    def display_meeting_header(self, event):
        selected_item = self.meetings_tree.selection()
        if not selected_item:
            return
        try:
            row_index, instance_index = map(int, selected_item[0].rsplit("_", 1))
        except (TypeError, ValueError):
            return

        row = self._get_fileusage_row(row_index)
        if row is None:
            return
        instances = row.get("file.AllExtensions.SharingHistory.Instances", [])
        if not isinstance(instances, list):
            instances = []

        self.file_treeview.set_data(
            row.drop(
                "file.AllExtensions.SharingHistory.Instances",
                errors="ignore"
            )
        )

        if 0 <= instance_index < len(instances):
            self.meeting_header.update_meeting(instances[instance_index], row)

    def display_event_header(self, event):
        selected_item = self.events_tree.selection()
        if not selected_item:
            return
        try:
            row_index, instance_index = map(int, selected_item[0].rsplit("_", 1))
        except (TypeError, ValueError):
            return

        row = self._get_fileusage_row(row_index)
        if row is None:
            return
        instances = row.get("file.AllExtensions.SharingHistory.Instances", [])
        if not isinstance(instances, list):
            instances = []

        self.file_treeview.set_data(
            row.drop(
                "file.AllExtensions.SharingHistory.Instances",
                errors="ignore"
            )
        )

        if 0 <= instance_index < len(instances):
            self.meeting_header.update_meeting(instances[instance_index], row)
