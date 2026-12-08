# OneDriveExplorer
# Copyright (C) 2025
#
# Compatibility adapter for the command-line entry point.  Parsing and export
# behavior live in ode.services so the GUI and CLI share the same workflow.

from __future__ import annotations

import logging
import os
import re
import time
from typing import Any

from ode.parsers.odl import load_cparser
from ode.console import ConsoleClear, ConsoleMessage, ConsoleProgress, ConsoleStatus
from ode.odl_concurrency import parse_parallel_setting, parse_workers_setting
from .exporting import ExportOptions, ExportService
from .logs import ODLService
from .models import AuxiliaryData, AuxiliaryResult, ParserUIContext, WorkflowCallbacks, WorkflowOptions
from .profile import ProfileService
from .workflow import OneDriveWorkflow


log = logging.getLogger(__name__)


class CLIParsingManager:
    """Thin command-line adapter around the shared :class:`OneDriveWorkflow`."""

    def __init__(self, args, q):
        self.args = args
        self.q = q
        self.start = time.time()
        self._last_progress_key = None
        self.odl_workers = parse_workers_setting(getattr(args, "odl_workers", "auto"))
        self.odl_parallel = parse_parallel_setting(getattr(args, "odl_parallel", "auto"))
        self.profile_service = ProfileService()
        self.odl_service = ODLService()
        self.export_options = ExportOptions(
            output_dir=args.output_dir,
            csv=args.csv,
            html=args.html,
            json=args.json,
            pretty=args.pretty,
            default_csv=True,
        )
        self.exporter = ExportService(status=self._status)
        self.workflow = OneDriveWorkflow(
            profiles=self.profile_service,
            callbacks=WorkflowCallbacks(
                status=self._status,
                result=self._on_result,
                auxiliary=self._on_auxiliary,
                log_source=self._on_log_source,
            ),
        )

    def _status(self, message: str) -> None:
        self._last_progress_key = None
        self.q.put(ConsoleStatus(message))

    def _progress(self, total, count, status: str) -> None:
        # Large DAT/recycle-bin/ODL workloads can produce thousands of progress
        # callbacks.  The terminal cannot display that resolution, so enqueue
        # at most one event per integer percentage (plus status changes).
        try:
            total_value = float(total)
            count_value = float(count)
            percent = int((count_value / total_value) * 100) if total_value > 0 else None
        except (TypeError, ValueError, ZeroDivisionError):
            percent = None

        key = (status, percent) if percent is not None else (status, total, count)
        if key == self._last_progress_key:
            return
        self._last_progress_key = key
        self.q.put(ConsoleProgress(total, count, status))

    def _clear_progress(self) -> None:
        self._last_progress_key = None
        self.q.put(ConsoleClear())

    def _message(self, message: str) -> None:
        self.q.put(ConsoleMessage(message))

    def _on_result(self, result, auxiliary: AuxiliaryData) -> None:
        self.exporter.export(result, auxiliary, self.export_options)
        elapsed = format((time.time() - self.start), ".4f")
        self._message(
            f"{result.file_count} file(s) - {result.deleted_count} deleted, "
            f"{result.folder_count} folder(s) in {elapsed} seconds"
        )
        self._clear_progress()

    def _on_auxiliary(self, event: AuxiliaryResult) -> None:
        if event.export:
            self.exporter.export_auxiliary(event.data, event.name, self.export_options)
        self._clear_progress()

    def _on_log_source(self, folder_name: str, pname: str) -> None:
        load_cparser(self.args.cstructs)
        dataframe = self.odl_service.parse_folder(
            folder_name,
            pname,
            workers=self.odl_workers,
            parallel=self.odl_parallel,
            log_enabled=bool(self.args.debug),
            log_level=logging.DEBUG,
            progress_callback=self._progress,
        )
        if not dataframe.empty:
            output = os.path.join(self.args.output_dir, f"{pname}_logs.csv")
            self.odl_service.save_csv(dataframe, output)
        self._clear_progress()

    def _workflow_options(self, *, registry_hive: Any = None, recycle_bin: Any = None) -> WorkflowOptions:
        return WorkflowOptions(
            registry_hive=self.args.REG_HIVE if registry_hive is None else registry_hive,
            recycle_bin=self.args.RECYCLE_BIN if recycle_bin is None else recycle_bin,
            legacy=False,
            parse_logs=bool(self.args.LOGS),
            ui=ParserUIContext(progress_callback=self._progress),
        )

    def _parse_standalone_logs(self) -> None:
        if not self.args.LOGS or self.args.LOGS is True:
            return

        load_cparser(self.args.cstructs)
        key_find = re.compile(r"Users/(?P<user>[^/]+)/AppData")
        pname = self.args.LOGS.replace("/", "\\").split(os.sep)[-2]
        key = re.findall(key_find, self.args.LOGS)
        _key = key[-1] if key else "ODL"
        self._status(f"Parsing OneDrive logs for {_key}. Please wait....")
        dataframe = self.odl_service.parse_folder(
            self.args.LOGS,
            pname,
            workers=self.odl_workers,
            parallel=self.odl_parallel,
            log_enabled=bool(self.args.debug),
            log_level=logging.DEBUG,
            progress_callback=self._progress,
        )
        output = os.path.join(self.args.output_dir, f"{pname}_logs.csv")
        self.odl_service.save_csv(dataframe, output)
        self._clear_progress()

    def start_parsing(self):
        self.start = time.time()
        if self.args.REG_HIVE:
            self.args.REG_HIVE = self.profile_service.resolve_registry_hive(
                self.args.REG_HIVE,
                self._status,
            )

        loose_sources = {
            "settings_dat": self.args.SETTINGS_DAT,
            "sync_engine": self.args.SYNC_ENGINE,
            "safe_delete": self.args.SAFE_DEL,
            "list_sync": self.args.LIST_SYNC,
            "files_on_demand": self.args.FILES_ON_DEMAND,
            "file_usage": self.args.FILE_USAGE_SYNC,
            "thumbnails": self.args.LIST_SYNC_THUMBNAILS,
        }

        if any(loose_sources.values()):
            self.workflow.parse_loose(loose_sources, self._workflow_options())

        self._parse_standalone_logs()

        if self.args.LIVE:
            self._status(f"Searching for OneDrive data in {self.args.LIVE}")
            for live_profile in self.profile_service.discover_live(status=self._status):
                self.workflow.parse_profile(
                    live_profile.profile,
                    self._workflow_options(
                        registry_hive=live_profile.registry_hive,
                        recycle_bin=live_profile.recycle_bin,
                    ),
                    user=live_profile.user,
                )

        elif self.args.PROFILE:
            profile = self.profile_service.build(self.args.PROFILE)
            self.workflow.parse_profile(profile, self._workflow_options())

    # Compatibility methods retained for code that imported the old manager API.
    def build_profile(self, profile_path, user=False):
        return self.profile_service.build(profile_path)

    def has_settings(self, data):
        from ode.utils import has_settings
        return has_settings(data)

    def parse_profile(self, profile, user=False):
        return self.workflow.parse_profile(profile, self._workflow_options(), user=user)
