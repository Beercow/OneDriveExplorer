from __future__ import annotations

import logging
from typing import Any


from ode.parsers import csv_file
from ode.parsers import dat as dat_parser
from ode.parsers import dat_legacy as dat_parser_legacy
from ode.parsers import onedrive as onedrive_parser
from ode.parsers import sqlite_db as sqlite_parser
from ode.parsers.Nucleus import fileusagesync, filesondemand, listsync, thumbnails

from .models import AuxiliaryData, OneDriveResult, ParserUIContext


log = logging.getLogger(__name__)


class OneDriveParsingService:
    """Shared parser facade used by both the CLI and GUI workflows."""

    def __init__(self):
        self.dat_parser = dat_parser.DATParser()
        self.dat_legacy_parser = dat_parser_legacy.DATParser()
        self.onedrive_parser = onedrive_parser.OneDriveParser()
        self.sqlite_parser = sqlite_parser.SQLiteParser()

    def parse_dat_settings(
        self,
        path: str,
        account: str,
        *,
        legacy: bool = False,
        ui: ParserUIContext | None = None,
    ) -> Any:
        ui = ui or ParserUIContext()

        if not legacy:
            settings, exit_code = self.dat_parser.parse_dat(path, account, **ui.kwargs())
        else:
            settings, exit_code = None, 1

        if exit_code == 1:
            log.info("%s failed to parse. Trying legacy parser.", path)
            settings = self.dat_legacy_parser.parse_dat(path, account, **ui.kwargs())

        return settings

    def parse_sqlite_settings(
        self,
        directory: Any = False,
        sync_engine: Any = False,
        safe_delete: Any = False,
    ) -> Any:
        return self.sqlite_parser.parse_sql(directory, sync_engine, safe_delete)

    def parse_list_sync(self, path: str) -> Any:
        return listsync.SQLiteTableExporter(path).get_list_sync_data()

    def parse_files_on_demand(self, path: str) -> Any:
        return filesondemand.SQLiteTableExporter(path).get_files_on_denamd_rows()

    def parse_file_usage(self, path: str) -> AuxiliaryData:
        # A file is opened as given (it may have been renamed on export); a
        # folder is searched for Microsoft.FileUsageSync.db.
        exporter = fileusagesync.SQLiteTableExporter(path)
        exporter.get_recent_files_formatted_spo()
        return AuxiliaryData(
            file_usage=exporter.df_data.copy(),
            file_usage_json=exporter.json_data,
        )

    def parse_thumbnails(self, path: str) -> AuxiliaryData:
        # A file is opened as given; a folder is searched for
        # Microsoft.ListSync.Thumbnails.db.
        exporter = thumbnails.SQLiteTableExporter(path)
        exporter.get_thumbnails()
        return AuxiliaryData(thumbnails=exporter.df.copy())

    def parse_csv_settings(self, path: str) -> tuple[Any, Any, Any]:
        return csv_file.parse_csv(path)

    def build_result(
        self,
        od_settings: Any,
        source: Any,
        name: str,
        *,
        registry_hive: Any = False,
        recycle_bin: Any = False,
        list_sync: Any = False,
        files_on_demand: Any = False,
        ui: ParserUIContext | None = None,
        source_kind: str = "onedrive",
    ) -> OneDriveResult | None:
        ui = ui or ParserUIContext()
        cache, df, rbin_df = self.onedrive_parser.parse_onedrive(
            od_settings,
            source,
            registry_hive,
            recycle_bin,
            list_sync,
            files_on_demand,
            **ui.kwargs(),
        )

        if not cache:
            return None

        account = cache.get("Account") if isinstance(cache, dict) else None
        return OneDriveResult(
            cache=cache,
            df=df,
            rbin_df=rbin_df,
            name=name,
            source=source,
            source_kind=source_kind,
            account=account,
        )
