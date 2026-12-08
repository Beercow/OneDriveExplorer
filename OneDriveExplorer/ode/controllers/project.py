import threading
import logging
from dataclasses import dataclass
from queue import Queue
from tkinter import filedialog

import pandas as pd

from ode.views.panels import ThumbnailDataWindow
from ode.views.panels.log_table import LogTablePanel

log = logging.getLogger(__name__)


@dataclass
class ProjectWidgets:
    root: object
    tv: object
    tv_frame: object
    search_entry: object
    breadcrumb: object
    file_manager: object
    progress_bar: object
    value_label: object
    message: object
    info_frame: object

    project_menu: object
    odl_menu: object
    odsmenu: object
    file_menu: object


@dataclass
class ProjectCallbacks:
    save_project: object
    snapshot_project: object
    snapshot_project_steps: object
    load_project: object

    widgets_disable: object
    widgets_normal: object

    clear_search: object
    clear_all: object
    check_if_ready: object
    sync_message: object
    bind_id: object

    load_images: object
    rebind: object

    log_manager: object
    run_background: object
    progress: object


@dataclass
class ProjectData:
    user_logs: dict
    file_items: object
    fus: object
    file_usage_frame: object
    od_thumbnails: object
    thumbnail_dataframes: dict
    thumbnail_icon: str
    log_capture_string: object
    busy_gif: str | None = None


class ProjectManager:
    def __init__(
        self,
        widgets,
        callbacks,
        data,
    ):
        self.widgets = widgets
        self.callbacks = callbacks
        self.data = data

        self.project_name = None
        self.image_cache = {}
        self._pending_image_cache = {}
        self._save_error = None
        self._snapshot_steps = None
        self._save_filename = None

    def load(self):
        filename = filedialog.askopenfilename(
            initialdir="/",
            title="Open",
            filetypes=(
                (
                    "OneDriveExplorer project file",
                    "*.ode_proj",
                ),
            ),
        )

        if not filename:
            return

        self.widgets.project_menu.entryconfig(
            "Load",
            state="disable",
        )

        self.widgets.root.unbind("<Alt-KeyPress-2>")

        self.widgets.message.unbind(
            "<Double-Button-1>",
            self.callbacks.bind_id,
        )

        # Recreate the new project's images while Tk is still on the caller's
        # thread, but keep the current project's image references alive until
        # its Treeview rows have actually been cleared.
        self._pending_image_cache = self.callbacks.load_images(filename) or {}

        threading.Thread(
            target=self._thread_load,
            args=(filename,),
            daemon=True,
        ).start()

    def _thread_load(self, filename):
        t1 = threading.Thread(
            target=self.callbacks.clear_all,
            daemon=True,
        )
        t1.start()

        self.widgets.root.after(
            200,
            self.callbacks.check_if_ready,
            t1,
            "lp",
        )

        self.callbacks.sync_message(self.widgets.root)

        self.widgets.root.event_generate("<Configure>")

        self.widgets.tv.grid_forget()

        self.callbacks.log_manager.delete_logs()

        t1.join()

        self.image_cache.clear()
        self.image_cache = self._pending_image_cache
        self._pending_image_cache = {}

        self.widgets.root.event_generate("<Configure>")

        self.project_name = filename

        queue = Queue()
        stop_event = threading.Event()

        threading.Thread(
            target=self.callbacks.load_project,
            args=(
                filename,
                queue,
                stop_event,
                self.widgets.tv,
                self.data.file_items,
                self.data.fus,
                self.data.file_usage_frame,
                self.widgets.progress_bar,
                self.widgets.value_label,
                self.image_cache,
            ),
            daemon=True,
        ).start()

        threading.Thread(
            target=self.parse_queue,
            args=(queue, self.project_name),
            daemon=True,
        ).start()

        self.widgets.project_menu.entryconfig(
            "Unload",
            state="normal",
        )

    def parse_queue(self, queue, project_name):
        self.callbacks.widgets_disable()

        self.widgets.search_entry.delete(0, "end")
        self.widgets.search_entry.state(["invalid"])
        self.widgets.search_entry.configure(
            state="disabled",
            cursor="arrow",
        )

        self.callbacks.clear_search()

        while True:
            data = queue.get()

            if "_logs.csv" in data[0]:
                self._add_log_table(
                    data[0],
                    data[1],
                )
                queue.task_done()

            if "_thumbnails.csv" in data[0]:
                self._add_thumbnails(data[1])
                queue.task_done()

            if data[0] == "done":
                self.widgets.progress_bar.stop()
                break

        self._project_import_complete(project_name)

    def _add_log_table(self, filename, dataframe):
        log_key = filename
        key = filename[:-9] if filename.endswith("_logs.csv") else filename

        table_frame = LogTablePanel(
            self.widgets.tv_frame.notebookContent,
            dataframe=dataframe,
            maxcellwidth=900,
            busy_gif=self.data.busy_gif,
        )
        table = table_frame.table

        table_frame._ode_tab_kind = "log"
        table_frame._ode_log_key = log_key

        self.widgets.tv_frame.add(
            table_frame,
            text=f"{key} Logs  ",
        )

        self.data.user_logs[log_key] = table
        try:
            self.widgets.file_manager.log_correlation.invalidate()
        except Exception:
            pass

    def _add_thumbnails(self, dataframe):
        self.data.od_thumbnails.load_csv(dataframe)

        if self.data.od_thumbnails.df.empty:
            return

        thumbnail_window = ThumbnailDataWindow(
            self.widgets.tv_frame,
            self.data.od_thumbnails.df,
            self.data.thumbnail_icon,
        )

        self.widgets.tv_frame.add(
            thumbnail_window,
            text="Thumbnails  ",
        )
        thumbnail_window._ode_search_key = str(thumbnail_window)
        thumbnail_window._ode_tab_id = self.widgets.tv_frame.tabs()[-1]
        self.data.thumbnail_dataframes[thumbnail_window._ode_search_key] = {
            "dataframe": thumbnail_window.df,
            "window": thumbnail_window,
            "profile_name": thumbnail_window.profile_name,
            "tab_id": thumbnail_window._ode_tab_id,
        }

    def _project_import_complete(self, project_name):
        self.data.file_usage_frame.set_data(
            self.data.fus.df_data
        )

        self.callbacks.widgets_normal()

        self._update_message_count()

        self.callbacks.rebind()

        project_name = project_name.split("/")[-1]

        self.project_name = project_name

        self.widgets.value_label["text"] = (
            f"{project_name} import complete"
        )

        self.widgets.progress_bar.configure(
            mode="determinate"
        )

        if len(self.widgets.tv_frame.tabs()) > 1:
            self.widgets.odl_menu.entryconfig(
                "Unload all ODL logs",
                state="normal",
            )

        if len(self.widgets.tv.get_children()) > 0:
            self.widgets.odsmenu.entryconfig(
                "Unload all files",
                state="normal",
            )

            self.widgets.file_menu.entryconfig(
                "Export 'OneDrive Folders'",
                state="normal",
            )

        self.widgets.tv.grid(
            row=1,
            column=0,
            sticky="nsew",
        )

    def save(self):
        self.save_as(self.project_name)

    def save_as(self, filename=None):
        if filename is None:
            filename = filedialog.asksaveasfilename(
                defaultextension=".ode_proj"
            )

        if not filename:
            return

        self.project_name = filename
        self._prepare_save_ui()

        try:
            thumbnail_df = self._thumbnail_dataframe()
            self._snapshot_steps = self.callbacks.snapshot_project_steps(
                self.widgets.tv,
                self.data.file_items,
                self.data.user_logs,
                self.widgets.root,
                self.data.file_usage_frame.profiles,
                thumbnail_df,
                progress=self.callbacks.progress,
            )
        except Exception as exc:
            log.exception("Unable to prepare project %s for save", filename)
            self._save_error = exc
            self._save_complete(None)
            return

        self._save_error = None
        self._save_filename = filename
        self.widgets.root.after_idle(self._advance_snapshot)

        self.widgets.project_menu.entryconfig(
            "Unload",
            state="normal",
        )

    def _advance_snapshot(self):
        """Capture a bounded batch, then return control to Tk before continuing."""
        if self._snapshot_steps is None:
            return

        try:
            next(self._snapshot_steps)
        except StopIteration as done:
            snapshot = done.value
            filename = self._save_filename
            self._snapshot_steps = None
            self._save_filename = None
            self.callbacks.run_background(
                self._save_snapshot,
                snapshot,
                filename,
                on_complete=self._save_complete,
                tag="project-save",
            )
            return
        except Exception as exc:
            filename = self._save_filename
            self._snapshot_steps = None
            self._save_filename = None
            log.exception("Unable to prepare project %s for save", filename)
            self._save_error = exc
            self._save_complete(None)
            return

        self.widgets.root.after(1, self._advance_snapshot)

    def _prepare_save_ui(self):
        """Freeze interactive state before the one-time Tk snapshot."""
        self.callbacks.widgets_disable()
        self.widgets.tv.grid_forget()

        self.widgets.file_manager.tv2.delete(
            *self.widgets.file_manager.tv2.get_children()
        )
        self.widgets.file_manager.tv3.delete(
            *self.widgets.file_manager.tv3.get_children()
        )

        self.widgets.search_entry.delete(0, "end")
        self.widgets.search_entry.state(["invalid"])
        self.widgets.search_entry.configure(
            state="disabled",
            cursor="arrow",
        )

        self.callbacks.clear_search()
        self.widgets.breadcrumb.unbind_left()
        self.widgets.breadcrumb.unbind_right()
        self.widgets.breadcrumb.unbind_up()
        self.widgets.breadcrumb.disable_crumbs()

    def _thumbnail_dataframe(self):
        thumbnail_df = pd.DataFrame()
        for tab_id in self.widgets.tv_frame.tabs():
            tab = self.widgets.tv_frame.get_frame(tab_id)
            if isinstance(tab, ThumbnailDataWindow):
                thumbnail_df = tab.df
        return thumbnail_df

    def _save_snapshot(self, snapshot, filename):
        try:
            progress_callback = None
            if self.callbacks.progress is not None:
                progress_callback = self.callbacks.progress.progress
            self.callbacks.save_project(
                snapshot,
                filename,
                progress=progress_callback,
            )
        except Exception as exc:
            self._save_error = exc

    def _save_complete(self, _handle):
        """Restore the GUI after worker serialization finishes."""
        self.callbacks.widgets_normal()
        self.widgets.breadcrumb.bindings()
        self.widgets.breadcrumb.enable_crumbs()

        self._update_message_count()
        self.callbacks.rebind()

        self.widgets.tv.grid(
            row=1,
            column=0,
            sticky="nsew",
        )

        if self._save_error is None:
            if self.callbacks.progress is not None:
                self.callbacks.progress.reset("Project saved successfully.")
            else:
                self.widgets.value_label["text"] = "Project saved successfully."
        else:
            log.error("Error saving project: %s", self._save_error)
            if self.callbacks.progress is not None:
                self.callbacks.progress.reset("Error saving project.")
            else:
                self.widgets.value_label["text"] = "Error saving project."

    def _update_message_count(self):
        log_text = self.data.log_capture_string.getvalue()
        self.widgets.message["text"] = len(log_text.split("\n")) - 1

        if "INFO," in log_text:
            self.widgets.message["background"] = ""
            self.widgets.message["foreground"] = ""

        if "WARNING," in log_text:
            self.widgets.message["background"] = "yellow"
            self.widgets.message["foreground"] = "black"

        if "ERROR," in log_text:
            self.widgets.message["background"] = "red"
            self.widgets.message["foreground"] = ""
