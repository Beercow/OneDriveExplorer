# OneDriveExplorer - file selection and metadata display
import ast
import re
import threading
import tkinter as tk


_BLOCKING_THREAD_TARGETS = {
    "start_parsing",
    "live_system",
    "load_project",
    "proj_parse",
    "odl",
}


def _thread_target_name(thread):
    """Return the default Thread target suffix without substring matching.

    Python names unnamed worker threads like ``Thread-4 (start_parsing)``.
    The old selection guard searched the string representation of every thread
    for ``"odl"``, which also matched the asynchronous ``odl_correlation``
    worker and temporarily disabled normal folder navigation.
    """
    name = str(getattr(thread, "name", ""))
    match = re.search(r"\(([^()]*)\)\s*$", name)
    if match:
        return match.group(1).strip().casefold()
    return name.strip().casefold()


def _selection_blocked_by_background_work(threads=None):
    threads = threading.enumerate() if threads is None else threads
    return any(_thread_target_name(thread) in _BLOCKING_THREAD_TARGETS for thread in threads)


class FileSelection:
    def __init__(self, manager, menu_data, details, details_frame):
        self.manager = manager
        self.menu_data = menu_data
        self.details = details
        self.details_frame = details_frame

    def __getattr__(self, name):
        return getattr(self.manager, name)

    def new_selection(self, event):
        if _selection_blocked_by_background_work():
            return

        cur_item = event.widget.selection()

        if str(event.widget) == '.!frame.!frame.!myscrollablenotebook.!frame2.!panedwindow.!frame.!treeview':
            self.file_pane()
        self.select_item(event)

        try:
            if self.cur_sel == f'{event.widget}{cur_item[0]}':
                return
        except Exception:
            return
        else:
            self.cur_sel = f'{event.widget}{cur_item[0]}'

            if self.menu_data['odl_cor']:
                # LogCorrelation owns debouncing, single-worker execution and
                # stale-request cancellation.  Calling it directly here keeps
                # all Tk reads on the Tk thread.
                self.get_info(event)

    def select_item(self, event):
        cur_item = event.widget.selection()
        if cur_item == ():
            return
        if str(event.widget) == '.!frame.!frame.!myscrollablenotebook.!frame2.!panedwindow.!frame3.!treeview':
            values = list(self.tv2.item(cur_item, 'values'))
        else:
            values = list(event.widget.item(cur_item, 'values'))
        if len(values) > 4:
            if values[0] != '':
                # Check for 'inRecycleBin' in any value
                in_recycle_bin = any('inrecyclebin' in value.lower() for value in values)
                # Determine the timestamp based on the conditions
                timestamp = "notificationTime: " if in_recycle_bin and values[1] == '' else ("DeleteTimeStamp: " if in_recycle_bin else "lastChange: ")

                if 'Date modified' in str(values[0]):
                    values[0] = str(values[0])[17:].split("\n")[0]
                values[0] = f'{timestamp}{values[0]}'
                values[1] = f'size: {values[1]}'

        try:
            tags = event.widget.item(cur_item, 'tags')[0]
        except Exception:
            tags = ''
        self.details.config(state='normal')
        self.details.delete('1.0', tk.END)
        for tab_index in reversed(range(1, self.details_frame.tab_count())):
            self.details_frame.delete_tab(tab_index)
        try:
            for line in values:
                if line == '' or line.startswith(('Metadata:', 'ListSync:', 'folderColor:')):
                    if line.startswith('Metadata:'):
                        _, value = line.split(": ", 1)
                        if not value:
                            continue
                        meta_result = ast.literal_eval(value)
                        tab2 = self.details_frame.add_tab('Metadata')
                        self.details_frame.meta_frame = self.details_frame.add_frame(tab2)
                        self.details_frame.get_resourceID(meta_result)
                        continue
                    if line.startswith('ListSync:'):
                        _, value = line.split(": ", 1)
                        if not value:
                            continue
                        offline_result = ast.literal_eval(value)
                        self.details_frame.get_resourceID(offline_result)
                        continue
                    continue
                self.details.insert(tk.END, f'{line}\n', tags)
        except IndexError:
            pass

        self.details.config(state='disable')
