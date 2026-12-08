"""Search and result-pane operations for OneDriveExplorer."""
from __future__ import annotations

from dataclasses import dataclass
from pprint import pformat
import tkinter as tk
from typing import Any

from .search_index import SearchTarget, metadata_from_values


@dataclass(frozen=True)
class SearchResultTarget:
    """Destination represented by one row in the search result Treeview."""

    source: str
    payload: dict[str, Any]


class SearchManager:
    """Search OneDrive, FileUsageSync, and thumbnail data as native sources."""

    def __init__(self, dependencies):
        self._dependencies = dependencies
        self._result_targets: dict[str, SearchResultTarget] = {}
        self._result_counter = 0

    def _get(self, name):
        return self._dependencies[name]()

    @staticmethod
    def _find_match(value, query, path=""):
        """Return the first matching leaf path/value from a nested value."""
        query = query.casefold()

        if isinstance(value, dict):
            for key, child in value.items():
                child_path = f"{path}.{key}" if path else str(key)
                match = SearchManager._find_match(child, query, child_path)
                if match is not None:
                    return match
            return None

        if isinstance(value, (list, tuple, set)):
            for index, child in enumerate(value):
                child_path = f"{path}[{index}]"
                match = SearchManager._find_match(child, query, child_path)
                if match is not None:
                    return match
            return None

        if isinstance(value, (bytes, bytearray, memoryview)):
            return None

        try:
            text = str(value)
        except Exception:
            return None

        if query in text.casefold():
            return path or "value", text
        return None

    @classmethod
    def _row_match(cls, row, query, *, excluded=()):
        excluded = {str(name).casefold() for name in excluded}
        for key, value in row.items():
            if str(key).casefold() in excluded:
                continue
            match = cls._find_match(value, query, str(key))
            if match is not None:
                return match
        return None

    def _next_result_iid(self, source):
        self._result_counter += 1
        return f"ode_search_{source}_{self._result_counter}"

    def _register_result(self, result_iid, source, **payload):
        """Register a result row independently from its native source ID."""
        self._result_targets[str(result_iid)] = SearchResultTarget(source, payload)

    def _target_from_tree(self, iid, *, folder=True, folder_shared="", tags=""):
        tv = self._get('tv')
        values = tuple(tv.item(iid, 'values'))
        images = tv.item(iid, 'image')
        image_key = images[0] if images else ""
        text = tv.item(iid, 'text')
        return SearchTarget(
            iid=iid,
            values=values,
            image_key=image_key,
            folder=folder,
            folder_shared=folder_shared,
            tags=tags,
            text=text,
            metadata=metadata_from_values(values, text),
        )

    def _collect_targets(self, item='', targets=None):
        """Collect every searchable OneDrive item, including detached files."""
        if targets is None:
            targets = []

        tv = self._get('tv')
        file_items = self._get('file_items')
        for child in tv.get_children(item):
            target = self._target_from_tree(child)
            targets.append(target)

            if child in file_items:
                folder_shared = target.metadata.get('shareditem', '')
                for file_iid in file_items[child]:
                    tags = 'red' if tv.item(file_iid, 'tags') else ''
                    targets.append(
                        self._target_from_tree(
                            file_iid,
                            folder=False,
                            folder_shared=folder_shared,
                            tags=tags,
                        )
                    )

            self._collect_targets(child, targets)
        return targets

    @staticmethod
    def _target_matches(target, query):
        # Preserve the existing behavior: direct OneDrive search matches the
        # complete tuple of values associated with the tree item.
        return query.casefold() in str(target.values).casefold()

    def _emit_onedrive_target(self, target, emitted):
        if target.iid in emitted:
            return
        emitted.add(target.iid)
        self._register_result(target.iid, "onedrive", iid=target.iid)
        self._get('Result')(
            self._get('root'),
            target.values,
            target.iid,
            target.image_key,
            folder=target.folder,
            folder_shared=target.folder_shared,
            tags=target.tags,
            images=self._get('result_images'),
            image_cache=self._get('s_image'),
            insert_callback=self._get('insert_search_result'),
        )

    def _emit_auxiliary(self, source, text, values=(), **payload):
        iid = self._next_result_iid(source)
        self._register_result(iid, source, **payload)
        self._get('insert_search_result')(iid, '', text, tuple(values), '')
        return iid

    @staticmethod
    def _fileusage_category(row, instance):
        participants = instance.get("Participants", []) if isinstance(instance, dict) else []
        participants = participants if isinstance(participants, list) else []
        participant_types = {
            str(participant.get("Type", ""))
            for participant in participants
            if isinstance(participant, dict)
        }

        if "Organizer" in participant_types:
            return "event"
        if isinstance(instance, dict) and instance.get("MeetingSubject") is not None:
            return "meeting"
        if "Sender" in participant_types:
            return "email"

        thread_id = row.get("file.ItemProperties.Shared.TeamsMessageThreadId")
        if isinstance(thread_id, str) and "notes" in thread_id.casefold():
            return "notes"
        return "chat"

    @staticmethod
    def _short(value, limit=150):
        text = str(value).replace("\r", " ").replace("\n", " ")
        return text if len(text) <= limit else f"{text[:limit - 3]}..."

    def _search_file_usage(self, query):
        frame = self._get('file_usage_frame')
        profiles = getattr(frame, 'profiles', {}) or {}
        query_folded = query.casefold()

        for profile_name, dataframe in tuple(profiles.items()):
            if dataframe is None or getattr(dataframe, 'empty', True):
                continue

            for row_position, (row_label, row) in enumerate(dataframe.iterrows()):
                row_dict = row.to_dict()
                instances = row_dict.get("file.AllExtensions.SharingHistory.Instances", [])
                if not isinstance(instances, list):
                    instances = []

                instance_matches = []
                for instance_index, instance in enumerate(instances):
                    match = self._find_match(
                        instance,
                        query_folded,
                        f"file.AllExtensions.SharingHistory.Instances[{instance_index}]",
                    )
                    if match is not None:
                        instance_matches.append((instance_index, instance, match))

                top_match = self._row_match(
                    row_dict,
                    query_folded,
                    excluded=("file.AllExtensions.SharingHistory.Instances",),
                )

                # A nested sharing-history match represents the exact visible
                # FileUsageSync item and therefore gets its own result.
                if instance_matches:
                    for instance_index, instance, match in instance_matches:
                        category = self._fileusage_category(row_dict, instance)
                        file_name = row_dict.get("file.FileName", "")
                        subject = instance.get("Subject", "") if isinstance(instance, dict) else ""
                        primary = subject or file_name or match[1]
                        text = (
                            f"{self._short(primary)}\n"
                            f"{match[0]}: {self._short(match[1])}"
                        )
                        self._emit_auxiliary(
                            "fileusage",
                            text,
                            values=("Source: FileUsageSync", f"Profile: {profile_name}"),
                            profile_name=profile_name,
                            row_label=row_label,
                            row_position=row_position,
                            instance_index=instance_index,
                            category=category,
                            row=row_dict,
                            matched_field=match[0],
                            matched_value=match[1],
                        )
                    continue

                if top_match is None:
                    continue

                # Top-level metadata belongs to the file itself.  FileUsageSync
                # displays sharing-history files through the first instance and
                # SharePoint-only rows through the SharePoint tree.
                if instances:
                    instance_index = 0
                    category = self._fileusage_category(row_dict, instances[0])
                else:
                    instance_index = None
                    category = "sharepoint"

                file_name = row_dict.get("file.FileName", "")
                text = (
                    f"{self._short(file_name or top_match[1])}\n"
                    f"{top_match[0]}: {self._short(top_match[1])}"
                )
                self._emit_auxiliary(
                    "fileusage",
                    text,
                    values=("Source: FileUsageSync", f"Profile: {profile_name}"),
                    profile_name=profile_name,
                    row_label=row_label,
                    row_position=row_position,
                    instance_index=instance_index,
                    category=category,
                    row=row_dict,
                    matched_field=top_match[0],
                    matched_value=top_match[1],
                )

    @staticmethod
    def _thumbnail_source_parts(source):
        """Accept both the new source registry and old DataFrame-only entries."""
        if isinstance(source, dict) and "dataframe" in source:
            return (
                source.get("dataframe"),
                source.get("window"),
                source.get("profile_name"),
                source.get("tab_id"),
            )
        return source, None, None, None

    def _search_thumbnails(self, query):
        sources = self._get('thumbnail_sources')
        for source_key, source in tuple(sources.items()):
            dataframe, _window, profile_name, _tab_id = self._thumbnail_source_parts(source)
            if dataframe is None or getattr(dataframe, 'empty', True):
                continue

            for row_position, (row_label, row) in enumerate(dataframe.iterrows()):
                row_dict = row.to_dict()
                match = self._row_match(row_dict, query, excluded=("thumbnail",))
                if match is None:
                    continue

                identity = (
                    row_dict.get("driveItemId")
                    or row_dict.get("fileSystemId")
                    or row_dict.get("listItemUniqueId")
                    or row_dict.get("localId")
                    or match[1]
                )
                profile_text = f" [{profile_name}]" if profile_name else ""
                text = (
                    f"Thumbnails{profile_text}\n"
                    f"  {self._short(identity)}\n"
                    f"  {match[0]}: {self._short(match[1])}"
                )
                self._emit_auxiliary(
                    "thumbnail",
                    text,
                    values=("Source: Thumbnails", f"Profile: {profile_name or ''}"),
                    source_key=source_key,
                    row_label=row_label,
                    row_position=row_position,
                    row={k: v for k, v in row_dict.items() if str(k).casefold() != "thumbnail"},
                    matched_field=match[0],
                    matched_value=match[1],
                )

    def search(self, item=''):
        self._get('root').update()
        query = self._get('search_entry').get()
        if len(query) == 0:
            return

        self._result_targets.clear()
        self._result_counter = 0

        self._get('search_entry').configure(state='disabled')
        self._get('search_entry').configure(cursor='arrow')
        self._get('btn').configure(state='disabled')
        self._get('breadcrumb').unbind_left()
        self._get('breadcrumb').unbind_right()
        self._get('breadcrumb').unbind_up()
        self._get('breadcrumb').disable_crumbs()
        self._get('tv').grid_forget()
        self._get('file_manager').tv2.delete(*self._get('file_manager').tv2.get_children())
        self._get('file_manager').tv3.delete(*self._get('file_manager').tv3.get_children())

        targets = self._collect_targets(item)
        emitted = set()
        for target in targets:
            if self._target_matches(target, query):
                self._emit_onedrive_target(target, emitted)

        # FileUsageSync and thumbnail data are first-class search sources.  A
        # match is returned even when it has no corresponding OneDrive item.
        self._search_file_usage(query)
        self._search_thumbnails(query)

    def search_result(self):
        self._get('breadcrumb').bindings()
        self._get('breadcrumb').enable_crumbs()
        self._get('search_entry').configure(state='normal')
        self._get('search_entry').configure(cursor='xterm')
        self._get('btn').configure(state='normal')
        self._get('rebind')()
        self._get('tv').grid(row=1, column=0, sticky='nsew')
        if len(self._get('search_entry').get()) == 0:
            return
        position = self._get('pwh').sash_coord(2)
        self._get('pwh').remove(self._get('file_manager').tv2)
        self._get('pwh').remove(self._get('file_manager').tab2)
        self._get('pwh').add(self._get('result_frame'), minsize=327, after=self._get('tv_pane_frame'))
        self._get('root').update_idletasks()
        self._get('pwh').sash_place(1, x=position[0], y=position[1])

    def _selected_result(self, event):
        selection = event.widget.selection()
        if not selection:
            return None, None
        iid = str(selection[0])
        return iid, self._result_targets.get(iid)

    def result_selected(self, event):
        """Preserve OneDrive details; show native auxiliary row details."""
        _iid, target = self._selected_result(event)
        if target is None:
            return
        if target.source == "onedrive":
            return self._get('file_manager').new_selection(event)

        details = self._get('details')
        payload = target.payload
        row = payload.get("row", {})
        header = "FileUsageSync" if target.source == "fileusage" else "Thumbnails"
        profile = payload.get("profile_name", "")
        match_line = f"Matched: {payload.get('matched_field', '')} = {payload.get('matched_value', '')}"
        text = f"Source: {header}\n"
        if profile:
            text += f"Profile: {profile}\n"
        text += f"{match_line}\n\n{pformat(row, sort_dicts=False, width=120)}"

        details.configure(state='normal')
        details.delete('1.0', tk.END)
        details.insert('1.0', text)
        details.configure(state='disable')

    def open_result(self, event):
        """Navigate a search hit to its native source view."""
        _iid, target = self._selected_result(event)
        if target is None:
            return
        if target.source == "onedrive":
            native_iid = target.payload.get("iid")
            self.clear_search()
            return self._get('file_manager').navigate_to_item(native_iid)

        payload = target.payload
        self.clear_search()

        if target.source == "fileusage":
            buttons = self._get('file_usage_buttons')
            category = payload.get("category", "sharepoint")
            button = buttons.get(category) or buttons.get("sharepoint")
            if button is not None:
                self._get('ui_state').switch_view(button)
            return self._get('file_usage_frame').navigate_to_search_hit(
                profile_name=payload.get("profile_name"),
                row_label=payload.get("row_label"),
                row_position=payload.get("row_position"),
                instance_index=payload.get("instance_index"),
                category=category,
            )

        if target.source == "thumbnail":
            self._get('ui_state').switch_view(self._get('od_btn'), True)
            source = self._get('thumbnail_sources').get(payload.get("source_key"))
            if source is None:
                return
            _dataframe, window, _profile_name, tab_id = self._thumbnail_source_parts(source)
            if window is None:
                return
            if tab_id:
                self._get('tv_frame').select(tab_id)
            window.select_dataframe_row(payload.get("row_label"))

    def clear_search(self):
        position = None
        self.clear_tvr()
        if len(self._get('pwh').panes()) == 3:
            position = self._get('pwh').sash_coord(1)
        self._get('pwh').remove(self._get('result_frame'))
        self._get('pwh').add(self._get('file_manager').tv2, minsize=80, width=170, after=self._get('tv_pane_frame'))
        self._get('pwh').add(self._get('file_manager').tab2, minsize=247, after=self._get('file_manager').tv2)
        if position:
            self._get('pwh').sash_place(2, x=position[0], y=position[1])
        self._get('details').config(state='normal')
        self._get('details').delete('1.0', tk.END)
        self._get('details').config(state='disable')
        for tab_index in reversed(range(1, self._get('details_frame').tab_count())):
            self._get('details_frame').delete_tab(tab_index)

    def clear_tvr(self):
        children = self._get('tvr').get_children()
        for child in children:
            self._get('tvr').delete(child)
        self._result_targets.clear()
