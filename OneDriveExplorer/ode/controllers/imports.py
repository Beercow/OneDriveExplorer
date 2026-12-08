import hashlib
import io
import os
import threading
from dataclasses import dataclass
from tkinter import filedialog

from PIL import ImageTk
from ode.services import ProfileService
from ode.views.dialogs import FileSelectDialog
from ode.views.panels import ThumbnailDataWindow


@dataclass
class ImportWidgets:
    root: object
    message: object
    progress_bar: object
    value_label: object
    tv_frame: object
    file_usage_frame: object


@dataclass
class ImportData:
    fus: object
    od_thumbnails: object
    image_cache: dict
    thumbnail_dataframes: dict
    application_path: str


@dataclass
class ImportCallbacks:
    start_parsing: object
    widgets_disable: object
    widgets_normal: object
    unbind_message: object
    progress: object = None


class ImportManager:
    def __init__(
        self,
        widgets,
        data,
        callbacks,
    ):
        self.widgets = widgets
        self.data = data
        self.callbacks = callbacks
        self.profile_service = ProfileService()

    def import_json(self) -> None:
        filename = filedialog.askopenfile(
            initialdir="/",
            title="Import OD JSON",
            filetypes=(("OneDrive json file", "*.json"),),
        )

        if filename:
            self.callbacks.unbind_message()

            threading.Thread(
                target=self.callbacks.start_parsing,
                args=("Import JSON", filename),
                daemon=True,
            ).start()

    def import_csv(self) -> None:
        fields = [
            ("OneDrive csv file", "_OneDrive.csv"),
            ("ListSync csv file", "_OneDrive_list_sync.csv"),
            ("FilesOnDemand csv file", "_OneDrive_fod.csv"),
            ("FileUsageSync csv file", "_FileUsageSync.csv"),
            ("Thumbnails csv file", "_thumbnails.csv"),
        ]

        icon_path = os.path.join(
            self.data.application_path,
            "Images",
            "titles",
            "table.ico",
        )

        FileSelectDialog(
            self.widgets.root,
            fields=fields,
            callback=self.on_files_selected,
            title="Import CSV Files",
            icon_path=icon_path,
        )

    def load_ind(self) -> None:
        fields = [
            ("Load <UserCid>.dat", "*.dat *.dat.previous"),
            ("Load SyncEngineDatabase.db", "SyncEngineDatabase.db"),
            ("Load SafeDelete.db", "SafeDelete.db"),
            ("Load NTUSER.DAT", "NTUSER.DAT"),
            ("Load $Recycle.Bin", "$Recycle.Bin"),
            ("Load Microsoft.ListSync.db", "Microsoft.ListSync.db"),
            (
                "Load Microsoft.FilesOnDemand.db",
                "Microsoft.FilesOnDemand.db",
            ),
            (
                "Load Microsoft.FileUsageSync.db",
                "Microsoft.FileUsageSync.db",
            ),
            (
                "Load Microsoft.ListSync.Thumbnails.db",
                "Microsoft.ListSync.Thumbnails.db",
            ),
        ]

        icon_path = os.path.join(
            self.data.application_path,
            "Images",
            "titles",
            "files_yellow_combine.ico",
        )

        FileSelectDialog(
            self.widgets.root,
            fields=fields,
            callback=self.threaded_on_files_selected,
            title="Load Individual Files",
            icon_path=icon_path,
        )

    def threaded_on_files_selected(self, file_paths) -> None:
        threading.Thread(
            target=self.on_files_selected,
            args=(file_paths,),
            daemon=True,
        ).start()

    def on_files_selected(self, file_paths) -> None:
        if "_OneDrive.csv" in file_paths:
            self._import_csv_files(file_paths)

        if "*.dat *.dat.previous" in file_paths:
            self._load_loose_files(file_paths)

    def _import_csv_files(self, file_paths) -> None:
        self.callbacks.unbind_message()

        threading.Thread(
            target=self.callbacks.start_parsing,
            args=("Import CSV", file_paths),
            daemon=True,
        ).start()

        if file_paths["_FileUsageSync.csv"] != "":
            self.callbacks.widgets_disable()

            self.data.fus.load_csv(
                file_paths["_FileUsageSync.csv"]
            )

            self.widgets.file_usage_frame.set_data(
                self.data.fus.df_data
            )

            self.callbacks.widgets_normal()

        if file_paths["_thumbnails.csv"] != "":
            self._load_thumbnails(
                file_paths["_thumbnails.csv"]
            )

    def _load_thumbnails(self, filename) -> None:
        self.callbacks.widgets_disable()

        self.data.od_thumbnails.load_csv(filename)

        if not self.data.od_thumbnails.df.empty:
            thumbnail = ThumbnailDataWindow(
                self.widgets.tv_frame,
                self.data.od_thumbnails.df,
                os.path.join(
                    self.data.application_path,
                    "Images",
                    "titles",
                    "OneDrive.ico",
                ),
            )

            self.widgets.tv_frame.add(
                thumbnail,
                text="Thumbnails  ",
            )
            thumbnail._ode_search_key = str(thumbnail)
            thumbnail._ode_tab_id = self.widgets.tv_frame.tabs()[-1]
            self.data.thumbnail_dataframes[thumbnail._ode_search_key] = {
                "dataframe": thumbnail.df,
                "window": thumbnail,
                "profile_name": thumbnail.profile_name,
                "tab_id": thumbnail._ode_tab_id,
            }

            self._cache_thumbnail_images(thumbnail)

        self.callbacks.widgets_normal()

    def _cache_thumbnail_images(self, thumbnail) -> None:
        for item in thumbnail.thumbnail_images:
            image = ImageTk.getimage(item)

            buffer = io.BytesIO()
            image.save(buffer, "PNG")

            digest = hashlib.sha1(
                buffer.getvalue()
            ).hexdigest()

            if digest not in self.data.image_cache:
                self.data.image_cache[digest] = item

    def _load_loose_files(self, file_paths) -> None:
        reghive = ""
        recbin = ""

        if file_paths["NTUSER.DAT"] != "":
            def status(message):
                # This method runs on the individual-file worker.  Route status
                # through the central GUI progress callback so no Tk widget is
                # ever touched from this thread.
                if self.callbacks.progress is not None:
                    self.callbacks.progress(None, None, message)

            reghive = self.profile_service.resolve_registry_hive(
                file_paths["NTUSER.DAT"],
                status,
            )

        if file_paths["$Recycle.Bin"] != "":
            recbin = file_paths["$Recycle.Bin"]

        self.callbacks.unbind_message()

        # ``_load_loose_files`` is already running on the worker created by
        # ``threaded_on_files_selected``.  Calling the parser directly avoids a
        # second nested worker and keeps one ordered progress stream for the
        # complete individual-file operation.
        self.callbacks.start_parsing(
            "loose",
            file_paths,
            reghive,
            recbin,
        )

