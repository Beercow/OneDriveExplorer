"""FileUsageData behavior for the File Usage panel."""

import numpy as np
import pandas as pd
class FileUsageDataMixin:
    def set_data(self, data: pd.DataFrame, profile_name=None, progress_callback=None):
        """Create a new profile from the supplied DataFrame."""

        if data.empty:
            return

        # Generate a profile name if one wasn't supplied
        if profile_name is None:
            self.profile_counter += 1
            profile_name = f"Profile {self.profile_counter}"

        # Make sure the name is unique
        original_name = profile_name
        counter = 2

        while profile_name in self.profiles:
            profile_name = f"{original_name} ({counter})"
            counter += 1

        # Store a copy so later modifications to the original
        # DataFrame don't affect this profile.
        self.profiles[profile_name] = data.copy()

        # Update dropdown
        self.profile_combo["values"] = list(self.profiles.keys())

        # Automatically select the newly-created profile
        self.profile_combo.set(profile_name)

        self.current_profile = profile_name
        self.data = self.profiles[profile_name]

        # Reset data structures that are rebuilt by populate_list()
        self.tree_data = {}

        self.populate_list(progress_callback=progress_callback)

        self.available_content["email"] |= (
            len(self.emails_tree.get_children()) > 0
        )

        self.available_content["meeting"] |= (
            len(self.meetings_tree.get_children()) > 0
        )

        self.available_content["event"] |= (
            len(self.events_tree.get_children()) > 0
        )

        self.available_content["chat"] |= (
            len(self.chats_tree.get_children()) > 0
        )

        self.available_content["notes"] |= (
            len(self.notes_tree.get_children()) > 0
        )

        self.available_content["sharepoint"] |= (
            len(self.files_tree.get_children()) > 0
        )

    def _activate_profile(self, profile_name):
        """Switch FileUsageSync data to *profile_name* and rebuild its views."""
        if not profile_name or profile_name not in self.profiles:
            return False

        selected_data = self.profiles[profile_name]
        needs_rebuild = self.current_profile != profile_name or self.data is not selected_data

        self.profile_combo.set(profile_name)
        self.current_profile = profile_name
        self.data = selected_data
        if needs_rebuild:
            self.tree_data = {}
            self.populate_list()

        self.profile_combo.selection_clear()
        self.profile_combo.master.focus_set()

        participant_view = getattr(self, "current_view", None) in getattr(
            self, "PARTICIPANT_VIEWS", {"meeting", "event", "chat", "notes"}
        )
        self._set_participants_pane_visible(participant_view)
        self._reset_participants_tree(show_heading=participant_view)
        self.file_treeview.clear()
        self.email_header.clear_email()
        self.meeting_header.clear_meeting()
        self.sp_header.clear_sp()
        self.sp_header.o_file_treeview.clear()
        return True

    def on_profile_selected(self, event=None):
        """Switch the active FileUsageFrame profile."""
        self._activate_profile(self.profile_combo.get())

    def populate_list(self, progress_callback=None):
        """Populate the meetings treeview."""

        # Clear existing treeview contents
        self.meetings_tree.delete(*self.meetings_tree.get_children())
        self.events_tree.delete(*self.events_tree.get_children())
        self.emails_tree.delete(*self.emails_tree.get_children())
        self.chats_tree.delete(*self.chats_tree.get_children())
        self.notes_tree.delete(*self.notes_tree.get_children())
        self.files_tree.delete(*self.files_tree.get_children())

        if self.data is None or self.data.empty:
            return

        total = len(self.data)
        last_percent = -1
        for position, (index, row) in enumerate(self.data.iterrows(), start=1):
            instances = row.get("file.AllExtensions.SharingHistory.Instances", [])

            if instances and not isinstance(instances, float):  # Ensure there are meetings
                for count, data in enumerate(instances):
                    unique_id = f"{index}_{count}"  # Ensure unique ID
                    participants = data.get("Participants", []) if isinstance(data, dict) else []
                    if not isinstance(participants, list):
                        participants = []
                    has_sender = any(
                        isinstance(participant, dict) and participant.get("Type") == "Sender"
                        for participant in participants
                    )
                    has_organizer = any(
                        isinstance(participant, dict) and participant.get("Type") == "Organizer"
                        for participant in participants
                    )

                    subject = data.get("Subject", '')
                    shared_by = data.get("SharedByDisplayName", '')
                    shared_time = data.get("SharedByTime", "")[:10] if data.get("SharedByTime") else ''

                    if has_organizer:
                        self.events_tree.insert("", "end", values=(subject,), iid=unique_id)

                    elif data.get('MeetingSubject') is not None:
                        self.meetings_tree.insert("", "end", values=(subject,), iid=unique_id)

                    elif has_sender:
                        self.emails_tree.insert(
                            "",
                            "end",
                            values=(f'{shared_by}\r{subject}', f'{shared_time}\r ',),
                            iid=unique_id
                        )

                    elif isinstance(row.get("file.ItemProperties.Shared.TeamsMessageThreadId"), str) and \
                            'notes' in row.get("file.ItemProperties.Shared.TeamsMessageThreadId"):

                        text = shared_by if subject == '' else subject

                        self.notes_tree.insert("", "end", values=(text,), iid=unique_id)

                    else:
                        chat_subject = self.get_chat_subject(data)
                        self.chats_tree.insert("", "end", values=(chat_subject,), iid=unique_id)
            else:
                container_name = row.get(
                    "file.ItemProperties.SemanticProperties.ContainerName",
                    np.nan
                )

                if pd.isna(container_name):
                    parts = [np.nan]
                else:
                    parts = str(container_name).split(" - ", 1)

                team = parts[0]
                sub = parts[1].strip() if len(parts) > 1 else np.nan

                if team not in self.tree_data:
                    self.tree_data[team] = {"indexes": set(), "children": {}}  # Store team index & children

                if pd.notna(sub) and str(sub).strip():
                    if sub not in self.tree_data[team]["children"]:
                        self.tree_data[team]["children"][sub] = set()
                    self.tree_data[team]["children"][sub].add(index)

                else:
                    self.tree_data[team]["indexes"].add(index)

            if progress_callback is not None and total:
                percent = int(100.0 * position / total)
                if percent != last_percent:
                    last_percent = percent
                    progress_callback(total, position, "Rendering FileUsage data. Please wait....")

        for parent, data in self.tree_data.items():
            team_indexes = data["indexes"]  # Get team indexes

            parent_id = self.files_tree.insert("", "end", text=parent, values=(team_indexes,))  # Parent node

            for child, child_indexes in sorted(data["children"].items()):
                self.files_tree.insert(parent_id, "end", text=child, values=(child_indexes,))  # Add child node

    def has_content(self, content_type):
        """Return True if any profile contains the specified content type."""
        return self.available_content.get(content_type, False)

    def get_chat_subject(self, chat_data):
        """Return the chat subject or a comma-separated list of participants if subject is empty."""
        subject = chat_data.get("Subject", "").strip()

        if not subject:  # If subject is empty, use participants
            participants = [p["DisplayName"] for p in chat_data.get("Participants", [])]
            subject = ", ".join(participants)

        return subject

    def _select_sharepoint_search_row(self, row_label, row_position):
        """Select the exact FileUsageSync row in the SharePoint file list."""
        target_labels = (str(row_position), str(row_label))

        for item in self.sp_header.tree.get_children(""):
            values = self.sp_header.tree.item(item, "values")
            if len(values) < 2:
                continue
            if str(values[1]) not in target_labels:
                continue

            self.sp_header.tree.selection_set(item)
            self.sp_header.tree.focus(item)
            self.sp_header.tree.see(item)
            self.sp_header.tree.focus_set()
            # Populate the SharePoint metadata pane synchronously instead of
            # waiting for the queued <<TreeviewSelect>> virtual event.
            self.on_teams_file_select(None)
            return True

        return False

    def navigate_to_search_hit(
        self,
        *,
        profile_name,
        row_label,
        row_position,
        instance_index=None,
        category="sharepoint",
    ):
        """Navigate a global-search hit to the native FileUsageSync item."""
        generation = getattr(self, "_search_navigation_generation", 0) + 1
        self._search_navigation_generation = generation

        if not self._activate_profile(profile_name):
            return False

        category_views = {
            "email": (self.show_emails_list, self.emails_tree),
            "meeting": (self.show_meetings_list, self.meetings_tree),
            "event": (self.show_events_list, self.events_tree),
            "chat": (self.show_chats_list, self.chats_tree),
            "notes": (self.show_notes_list, self.notes_tree),
        }

        if category in category_views and instance_index is not None:
            show_view, tree = category_views[category]
            show_view()
            item_id = f"{row_label}_{instance_index}"
            if not tree.exists(item_id):
                # Existing FileUsageSync code uses DataFrame indexes as tree
                # ids.  If an imported frame has a non-default index, fall
                # back to the positional row used by its selection handlers.
                item_id = f"{row_position}_{instance_index}"
            if tree.exists(item_id):
                tree.selection_set(item_id)
                tree.focus(item_id)
                tree.see(item_id)
                tree.event_generate("<<TreeviewSelect>>")
                return True
            return False

        self.show_sp_list()
        target_labels = {str(row_label), str(row_position)}

        def iter_items(parent=""):
            for item in self.files_tree.get_children(parent):
                yield item
                yield from iter_items(item)

        target_item = None
        for item in iter_items():
            values = self.files_tree.item(item, "values")
            if not values:
                continue
            indexes = str(values[0])
            if any(label in indexes.replace("{", " ").replace("}", " ").replace(",", " ").split() for label in target_labels):
                target_item = item
                break

        if target_item is None:
            return False

        # Open ancestors so the selected team/channel is visible.
        parent = self.files_tree.parent(target_item)
        while parent:
            self.files_tree.item(parent, open=True)
            parent = self.files_tree.parent(parent)

        self.files_tree.selection_set(target_item)
        self.files_tree.focus(target_item)
        self.files_tree.see(target_item)

        # Populate the second-level SharePoint file list synchronously.  The
        # Treeview will also queue <<TreeviewSelect>> for the container; that
        # queued handler can rebuild the file list and wipe the selection, so
        # we select once now and once again at idle after Tk drains that event.
        self.on_sp_select(None)
        selected = self._select_sharepoint_search_row(row_label, row_position)

        def finalize_selection():
            if getattr(self, "_search_navigation_generation", 0) != generation:
                return
            if target_item not in self.files_tree.selection():
                return
            self.on_sp_select(None)
            self._select_sharepoint_search_row(row_label, row_position)

        self.after_idle(finalize_selection)
        return selected
