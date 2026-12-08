import logging
import os
import re
import threading
import time
from dataclasses import dataclass
from tkinter import filedialog


from ode.odl_concurrency import parse_parallel_setting, parse_workers_setting
from ode.pathutils import windows_parent_name
from ode.services import ODLService
from ode.views.panels import ThumbnailDataWindow
from ode.views.panels.log_table import LogTablePanel



@dataclass
class LogWidgets:
    root: object
    tv: object
    tv_frame: object
    info_frame: object
    search_entry: object
    breadcrumb: object
    file_manager: object
    progress_bar: object
    value_label: object
    message: object
    odl_menu: object
    project_menu: object
    busy_gif: str | None = None


@dataclass
class LogLoadResult:
    profile_name: str
    dataframe: object
    elapsed: float


class LogManager:
    def __init__(
        self,
        widgets,
        user_logs,
        menu_data,
        widgets_disable,
        widgets_normal,
        save_project,
        log_capture_string,
        on_logs_deleted=None,
        run_background=None,
        dispatcher=None,
        progress_callback=None,
    ):
        self.widgets = widgets
        self.user_logs = user_logs
        self.menu_data = menu_data
        self.widgets_disable = widgets_disable
        self.widgets_normal = widgets_normal
        self.save_project = save_project
        self.log_capture_string = log_capture_string
        self.on_logs_deleted = on_logs_deleted
        self.run_background = run_background
        self.dispatcher = dispatcher
        self.progress_callback = progress_callback
        self.service = ODLService()

    def _concurrency_settings(self):
        """Return current GUI ODL concurrency overrides.

        Zero/``auto`` workers and ``auto`` parallel mode are represented as
        ``None`` so the shared parser can choose from the actual workload.
        Preferences are read at parse time, so changes apply without restart.
        """
        workers = parse_workers_setting(self.menu_data.get("odl_workers", 0))
        parallel = parse_parallel_setting(
            self.menu_data.get("odl_parallel", "auto")
        )
        return workers, parallel

    def _apply_progress(self, total, count, status):
        """Apply ODL progress to Tk widgets on the Tk thread.

        Profile parsing enters log processing through ``_gui_status()``, which
        starts the shared progress bar in indeterminate mode.  Changing the
        mode alone does not cancel ttk.Progressbar's ``start()`` timer; the
        timer keeps calling ``step()`` and fights with the real ODL percentage.
        Stop that timer before switching to determinate progress.
        """
        if not total:
            percent = 0.0
        else:
            percent = round(100.0 * count / float(total), 1)

        self.widgets.progress_bar.stop()
        self.widgets.progress_bar.configure(mode="determinate")
        self.widgets.progress_bar["value"] = percent
        self.widgets.value_label["text"] = f"{status} {percent}%"

    def _progress(self, total, count, status):
        """Receive parser progress without letting worker threads touch Tk."""
        if self.progress_callback is not None:
            self.progress_callback(total, count, status)
            return
        if self.dispatcher is not None and not self.dispatcher.on_tk_thread():
            self.dispatcher.post(self._apply_progress, total, count, status)
            return
        self._apply_progress(total, count, status)

    def open_folder(self):
        folder_name = filedialog.askdirectory(
            initialdir="/",
            title="Open log folder",
        )

        if folder_name:
            self._start_load(folder_name)

    def import_csv(self):
        filename = filedialog.askopenfile(
            initialdir="/",
            title="Import log CSV",
            filetypes=(("ODL csv file", "*.csv"),),
        )

        if filename:
            self._start_load(filename, True)

    def _start_load(self, folder_name, csv=False):
        """Start a user-requested ODL load and restore UI state on completion.

        The parsing work stays off the Tk thread, but the completion callback is
        marshalled back through ``TkTaskRunner`` when available.  Profile parsing
        calls ``load`` directly and owns its own outer UI completion path, so it
        intentionally bypasses this helper.
        """
        if self.run_background is not None:
            return self.run_background(
                self.load,
                folder_name,
                csv,
                on_complete=self._load_complete,
                tag="odl",
            )

        # Compatibility fallback for callers that construct LogManager outside the
        # GUI composition root.  Schedule the completion work back on Tk.
        def worker():
            try:
                self.load(folder_name, csv)
            finally:
                try:
                    self.widgets.root.after(0, self._load_complete, None)
                except Exception:
                    pass

        thread = threading.Thread(target=worker, daemon=True)
        thread.start()
        return thread

    def _load_complete(self, _handle=None):
        """Restore controls and enable actions after a standalone ODL load."""
        self.widgets_normal()

        if len(self.widgets.tv_frame.tabs()) > 1:
            self.widgets.odl_menu.entryconfig(
                "Unload all ODL logs",
                state="normal",
            )
            self.widgets.project_menu.entryconfig(
                "Save",
                state="normal",
            )
            self.widgets.root.bind(
                "<Alt-s>",
                lambda event=None: self.save_project(),
            )
            self.widgets.project_menu.entryconfig(
                "SaveAs",
                state="normal",
            )

    def parse_profile_source(self, folder_name, profile_name=None):
        """Parse a profile ODL source without touching Tk widgets.

        Profile workflows already run on a background thread.  Keeping this
        method UI-free lets the GUI create the corresponding notebook tab on
        the Tk thread after parsing completes.
        """
        start = time.time()
        pname = profile_name or windows_parent_name(folder_name)
        workers, parallel = self._concurrency_settings()
        dataframe = self.service.parse_folder(
            folder_name,
            pname,
            workers=workers,
            parallel=parallel,
            log_enabled=True,
            log_sink=self.log_capture_string,
            progress_callback=self._progress,
        )

        if self.menu_data.get("odl_save", False) and not dataframe.empty:
            log_output = f'{self.menu_data["path"]}/{pname}_logs.csv'
            try:
                self.service.save_csv(dataframe, log_output)
            except Exception as exc:
                logging.error(exc)

        return LogLoadResult(
            profile_name=pname,
            dataframe=dataframe,
            elapsed=time.time() - start,
        )

    def render_profile_result(self, result):
        """Create the profile log tab on the Tk thread."""
        if result is None:
            return
        self._create_table(result.profile_name, result.dataframe)
        self._update_message_count()

    def load(self, folder_name, csv=False, profile_name=None):
        self.widgets_disable()

        self.widgets.search_entry.configure(state="disabled")
        self.widgets.search_entry.configure(cursor="arrow")

        self.widgets.breadcrumb.unbind_left()
        self.widgets.breadcrumb.unbind_right()
        self.widgets.breadcrumb.unbind_up()
        self.widgets.breadcrumb.disable_crumbs()

        self.widgets.file_manager.tv2.delete(
            *self.widgets.file_manager.tv2.get_children()
        )
        self.widgets.file_manager.tv3.delete(
            *self.widgets.file_manager.tv3.get_children()
        )

        key_find = re.compile(r"Users/(?P<user>[^/]+)/AppData")

        self.widgets.progress_bar.stop()
        start = time.time()

        if csv:
            pname = (
                folder_name.name
                .replace("/", "\\")
                .split(os.sep)[-1]
                .split("_")[0]
            )
            key = folder_name.name.split("/")[-1].split("_")[0]

            self.widgets.progress_bar.configure(mode="indeterminate")
            self.widgets.value_label["text"] = (
                f"Parsing log files for {key}. Please wait...."
            )
            self.widgets.progress_bar.start()

            odl = self.service.load_csv(folder_name.name)

        else:
            pname = profile_name or windows_parent_name(folder_name)

            key = re.findall(key_find, folder_name)

            if len(key) == 0:
                key = "ODL"
            else:
                key = key[-1]

            workers, parallel = self._concurrency_settings()
            odl = self.service.parse_folder(
                folder_name,
                pname,
                workers=workers,
                parallel=parallel,
                log_enabled=True,
                log_sink=self.log_capture_string,
                progress_callback=self._progress,
            )

        self._create_table(pname, odl)

        self.widgets.progress_bar.stop()

        if self.menu_data["odl_save"] is True and not csv:
            log_output = (
                f'{self.menu_data["path"]}/{pname}_logs.csv'
            )

            try:
                self.widgets.value_label["text"] = (
                    f"Saving {pname}_logs.csv. Please wait...."
                )
                self.widgets.progress_bar.configure(mode="indeterminate")
                self.widgets.progress_bar.start()

                self.service.save_csv(odl, log_output)

            except Exception as exc:
                logging.error(exc)

        self.widgets.progress_bar.stop()
        self.widgets.progress_bar.configure(mode="determinate")
        self.widgets.value_label["text"] = (
            "Parsing complete. "
            f"{format((time.time() - start), '.4f')} seconds"
        )

        self._update_message_count()

    def _next_log_key(self, pname):
        """Return a stable, unique backing key for a log tab."""
        base = f"{pname}_logs.csv"
        if base not in self.user_logs:
            return base

        suffix = 2
        while True:
            candidate = f"{pname}({suffix})_logs.csv"
            if candidate not in self.user_logs:
                return candidate
            suffix += 1

    def _create_table(self, pname, dataframe):
        if dataframe.empty:
            return

        tb = LogTablePanel(
            self.widgets.tv_frame.notebookContent,
            dataframe=dataframe,
            maxcellwidth=900,
            busy_gif=self.widgets.busy_gif,
        )
        pt = tb.table

        log_key = self._next_log_key(pname)
        tb._ode_tab_kind = "log"
        tb._ode_log_key = log_key

        self.widgets.tv_frame.add(
            tb,
            text=f"{pname} Logs  ",
        )

        self.user_logs[log_key] = pt
        try:
            self.widgets.file_manager.log_correlation.invalidate()
        except Exception:
            pass

    def _update_message_count(self):
        log_text = self.log_capture_string.getvalue()

        mcount = len(log_text.split("\n")) - 1
        self.widgets.message["text"] = mcount

        if "INFO," in log_text:
            self.widgets.message["background"] = ""
            self.widgets.message["foreground"] = ""

        if "WARNING," in log_text:
            self.widgets.message["background"] = "yellow"
            self.widgets.message["foreground"] = "black"

        if "ERROR," in log_text:
            self.widgets.message["background"] = "red"
            self.widgets.message["foreground"] = ""

    def delete_logs(self):
        """Remove all ODL log tabs and associated widgets."""
        for tab_id in self.widgets.tv_frame.tabs():
            tab_text = self.widgets.tv_frame.tab(tab_id)["text"].strip()
            tab_frame = self.widgets.tv_frame.get_frame(tab_id)

            if tab_text == "OneDrive Folders" or isinstance(tab_frame, ThumbnailDataWindow):
                continue

            self.widgets.tv_frame.close(tab_id)

        # Remove log-related frames created outside the notebook.
        for item in self.widgets.root.winfo_children():
            if ".!frame" in str(item):
                if str(item) == ".!frame":
                    continue
                item.destroy()

        # Remove log-related frames from the information notebook.  A
        # PandasTable hosted here binds <Configure> on this reusable frame;
        # clear that binding before destroying the table.
        try:
            self.widgets.info_frame.unbind("<Configure>")
        except Exception:
            pass
        for item in self.widgets.info_frame.winfo_children():
            if ".!notebook.!frame." in str(item):
                item.destroy()

        self.user_logs.clear()
        try:
            self.widgets.file_manager.log_correlation.invalidate()
        except Exception:
            pass

        self.widgets.odl_menu.entryconfig(
            "Unload all ODL logs",
            state="disable",
        )

        if (
            len(self.widgets.tv.get_children()) == 0
            and len(self.widgets.tv_frame.tabs()) == 1
        ):
            self.widgets.project_menu.entryconfig(
                "Save",
                state="disable",
            )
            self.widgets.root.unbind("<Alt-s>")
            self.widgets.project_menu.entryconfig(
                "SaveAs",
                state="disable",
            )
            self.widgets.project_menu.entryconfig(
                "Unload",
                state="disable",
            )

            if self.on_logs_deleted:
                self.on_logs_deleted()
