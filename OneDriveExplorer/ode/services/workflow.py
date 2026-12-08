from __future__ import annotations

import logging
import os
from typing import Any


from ode.pathutils import windows_parent_name

from .models import AuxiliaryData, AuxiliaryResult, WorkflowCallbacks, WorkflowOptions
from .parsing import OneDriveParsingService
from .profile import ProfileService


log = logging.getLogger(__name__)


class OneDriveWorkflow:
    """UI-neutral OneDrive parsing orchestration.

    CLI and GUI code should adapt results through callbacks rather than duplicate
    the source-selection and parser sequencing logic here.
    """

    def __init__(
        self,
        parsing: OneDriveParsingService | None = None,
        profiles: ProfileService | None = None,
        callbacks: WorkflowCallbacks | None = None,
    ):
        self.parsing = parsing or OneDriveParsingService()
        self.profiles = profiles or ProfileService()
        self.callbacks = callbacks or WorkflowCallbacks()

    def _status(self, message: str) -> None:
        log.info(message)
        self.callbacks.status(message)

    @staticmethod
    def _merge_auxiliary(left: AuxiliaryData, right: AuxiliaryData) -> AuxiliaryData:
        return AuxiliaryData(
            file_usage=(
                right.file_usage.copy()
                if not right.file_usage.empty
                else left.file_usage.copy()
            ),
            file_usage_json=(
                right.file_usage_json
                if right.file_usage_json is not None
                else left.file_usage_json
            ),
            thumbnails=(
                right.thumbnails.copy()
                if not right.thumbnails.empty
                else left.thumbnails.copy()
            ),
        )

    def _emit_result(
        self,
        od_settings: Any,
        source: Any,
        name: str,
        options: WorkflowOptions,
        *,
        list_sync: Any = False,
        files_on_demand: Any = False,
        auxiliary: AuxiliaryData | None = None,
        save: bool = True,
        source_kind: str = "onedrive",
        registry_hive: Any = None,
        recycle_bin: Any = None,
    ):
        self._status("Building folder list. Please wait....")
        result = self.parsing.build_result(
            od_settings,
            source,
            name,
            registry_hive=(options.registry_hive if registry_hive is None else registry_hive),
            recycle_bin=(options.recycle_bin if recycle_bin is None else recycle_bin),
            list_sync=list_sync,
            files_on_demand=files_on_demand,
            ui=options.ui,
            source_kind=source_kind,
        )
        if result is not None:
            # save is retained as result metadata behavior at the adapter layer;
            # imported CSV data sets save=False in GUI and can inspect source_kind.
            result.source_kind = source_kind if save else f"{source_kind}:no-export"
            self.callbacks.result(result, (auxiliary or AuxiliaryData()).copy())
        return result

    def parse_loose(
        self,
        sources: dict[str, Any],
        options: WorkflowOptions | None = None,
    ) -> None:
        options = options or WorkflowOptions()
        list_sync = False

        thumbnail_path = sources.get("thumbnails") or ""
        if thumbnail_path:
            self._status("Gathering thumbnail data. Please wait....")
            aux = self.parsing.parse_thumbnails(thumbnail_path)
            if not aux.thumbnails.empty:
                self.callbacks.auxiliary(AuxiliaryResult(aux.copy(), "", export=True))

        list_sync_path = sources.get("list_sync") or ""
        if list_sync_path:
            self._status("Gathering offline data. Please wait....")
            list_sync = self.parsing.parse_list_sync(list_sync_path)
            if list_sync is not None and not list_sync.df_list_sync.empty:
                self._emit_result(
                    False,
                    list_sync_path,
                    list_sync.account,
                    options,
                    list_sync=list_sync,
                    source_kind="list_sync",
                    registry_hive=False,
                    recycle_bin=False,
                )

        fod_path = sources.get("files_on_demand") or ""
        if fod_path:
            self._status("Gathering files on demand data. Please wait....")
            fod = self.parsing.parse_files_on_demand(fod_path)
            if fod is not None and not fod.df.empty:
                self._emit_result(
                    False,
                    fod_path,
                    fod.account,
                    options,
                    files_on_demand=fod,
                    source_kind="files_on_demand",
                    registry_hive=False,
                    recycle_bin=False,
                )

        file_usage_path = sources.get("file_usage") or ""
        if file_usage_path:
            self._status("Gathering file usage data. Please wait....")
            aux = self.parsing.parse_file_usage(file_usage_path)
            if not aux.file_usage.empty or aux.file_usage_json is not None:
                export_aux = not any((
                    sources.get("settings_dat"),
                    sources.get("sync_engine"),
                    sources.get("safe_delete"),
                ))
                self.callbacks.auxiliary(
                    AuxiliaryResult(aux.copy(), "", export=export_aux)
                )

        dat_path = sources.get("settings_dat") or ""
        if dat_path:
            account = os.path.dirname(dat_path.replace("/", "\\")).rsplit("\\", 1)[-1]
            name = f"{account}_{os.path.split(dat_path)[1]}"
            settings = self.parsing.parse_dat_settings(
                dat_path,
                account,
                legacy=options.legacy,
                ui=options.ui,
            )
            if settings is not None and not settings.df.empty:
                self._emit_result(
                    settings,
                    dat_path,
                    name,
                    options,
                    list_sync=list_sync,
                    source_kind="settings_dat",
                )

        sync_engine = sources.get("sync_engine") or ""
        safe_delete = sources.get("safe_delete") or ""
        if sync_engine or safe_delete:
            self._status("Parsing settings SQLite. Please wait....")
            settings = self.parsing.parse_sqlite_settings(False, sync_engine, safe_delete)
            source = [sync_engine, safe_delete]
            if settings is not None:
                self._emit_result(
                    settings,
                    source,
                    settings.account,
                    options,
                    list_sync=list_sync,
                    source_kind="settings_sqlite",
                )

    def parse_profile_path(
        self,
        profile_path: str,
        options: WorkflowOptions | None = None,
        *,
        user: str | bool = False,
    ) -> None:
        options = options or WorkflowOptions()
        profile = self.profiles.build(profile_path)
        self.parse_profile(profile, options, user=user)

    def parse_profile(
        self,
        profile: dict[str, Any],
        options: WorkflowOptions | None = None,
        *,
        user: str | bool = False,
    ) -> None:
        options = options or WorkflowOptions()
        list_sync = False

        for key, value in profile.items():
            log.info("Profile=%s", key)

            if key == "logs":
                if options.parse_logs:
                    for folder_name in value:
                        if user:
                            pname = f"{user}_{windows_parent_name(folder_name)}"
                        else:
                            pname = windows_parent_name(folder_name)
                        self.callbacks.log_source(folder_name, pname)
                continue

            # Never carry ListSync state from one account into the next.
            list_sync = False

            if "listsync" in value:
                directory = value["listsync"].replace("/", "\\")
                list_sync_path = f"{directory}\\Microsoft.ListSync.db"
                fod_path = f"{directory}\\Microsoft.FilesOnDemand.db"

                self._status("Gathering offline data. Please wait....")
                list_sync = self.parsing.parse_list_sync(list_sync_path)
                if list_sync is not None and not list_sync.df_list_sync.empty:
                    self._emit_result(
                        False,
                        list_sync_path,
                        key,
                        options,
                        list_sync=list_sync,
                        source_kind="list_sync",
                        registry_hive=False,
                        recycle_bin=False,
                    )

                self._status("Gathering files on demand data. Please wait....")
                fod = self.parsing.parse_files_on_demand(fod_path)
                if fod is not None and not fod.df.empty:
                    self._emit_result(
                        False,
                        fod_path,
                        key,
                        options,
                        files_on_demand=fod,
                        source_kind="files_on_demand",
                        registry_hive=False,
                        recycle_bin=False,
                    )

                auxiliary = AuxiliaryData()

                self._status("Gathering file usage data. Please wait....")
                file_usage = self.parsing.parse_file_usage(directory)
                auxiliary = self._merge_auxiliary(auxiliary, file_usage)

                self._status("Gathering thumbnail data. Please wait....")
                thumbnail_data = self.parsing.parse_thumbnails(directory)
                auxiliary = self._merge_auxiliary(auxiliary, thumbnail_data)

                if not auxiliary.empty:
                    self.callbacks.auxiliary(
                        AuxiliaryResult(
                            auxiliary.copy(),
                            f"{user}_{key}" if user else key,
                            export=True,
                        )
                    )

            if "settings" in value:
                directory = value["settings"].replace("/", "\\")
                self._status("Building folder list. Please wait....")

                for _path, _subdirs, files in os.walk(directory):
                    for filename in files:
                        if not filename.endswith(".dat"):
                            continue
                        if filename.endswith("import.dat") or filename.endswith("screenshot.dat"):
                            continue

                        dat_path = os.path.join(_path, filename)
                        settings = self.parsing.parse_dat_settings(
                            dat_path,
                            key,
                            legacy=options.legacy,
                            ui=options.ui,
                        )
                        if settings is None or settings.df.empty:
                            continue

                        name = (
                            f"{user}_{settings.account}_{filename}"
                            if user
                            else f"{settings.account}_{filename}"
                        )
                        self._emit_result(
                            settings,
                            dat_path,
                            name,
                            options,
                            list_sync=list_sync,
                            source_kind="settings_dat",
                        )

                self._status("Parsing SyncEngine/SafeDelete db. Please wait....")
                settings = self.parsing.parse_sqlite_settings(directory)
                if settings is not None and not settings.df.empty:
                    name = f"{user}_{key}" if user else key
                    self._emit_result(
                        settings,
                        directory,
                        name,
                        options,
                        list_sync=list_sync,
                        source_kind="settings_sqlite",
                    )

    def parse_import_csv(
        self,
        path: str,
        options: WorkflowOptions | None = None,
    ) -> None:
        options = options or WorkflowOptions()
        settings, list_sync, fod = self.parsing.parse_csv_settings(path)
        if settings or list_sync or fod:
            self._emit_result(
                settings,
                path,
                "",
                options,
                list_sync=list_sync,
                files_on_demand=fod,
                save=False,
                source_kind="csv_import",
            )
