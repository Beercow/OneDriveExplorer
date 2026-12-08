from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import pandas as pd

from ode.app_meta import VERSION
from ode.evidence import get_ledger, wal_recovery_enabled
from ode.renderers.csv_file import print_csv
from ode.renderers.html import print_html
from ode.renderers.json import print_json

from .models import AuxiliaryData, OneDriveResult


log = logging.getLogger(__name__)


@dataclass(frozen=True)
class ExportOptions:
    output_dir: str = "."
    csv: bool = False
    html: bool = False
    json: bool = False
    pretty: bool = False
    default_csv: bool = False

    @property
    def enabled(self) -> bool:
        return self.csv or self.html or self.json or self.default_csv


class ExportService:
    """Single export implementation shared by CLI and GUI callers."""

    def __init__(self, status: Callable[[str], None] | None = None):
        self.status = status or (lambda _message: None)

    @staticmethod
    def _comment(cache: dict) -> str:
        return json.dumps({
            "Path": cache.get("Path"),
            "Name": cache.get("Name"),
            "Hash": cache.get("Hash"),
            "Account": cache.get("Account"),
        })

    def export(
        self,
        result: OneDriveResult,
        auxiliary: AuxiliaryData,
        options: ExportOptions,
    ) -> None:
        self.export_data(
            cache=result.cache,
            df=result.df,
            rbin_df=result.rbin_df,
            name=result.name,
            auxiliary=auxiliary,
            options=options,
        )

    def export_auxiliary(
        self,
        auxiliary: AuxiliaryData,
        name: str,
        options: ExportOptions,
    ) -> None:
        self.export_data(
            cache={"Path": "", "Name": "", "Hash": "", "Account": ""},
            df=pd.DataFrame(),
            rbin_df=pd.DataFrame(),
            name=name,
            auxiliary=auxiliary,
            options=options,
        )

    def export_data(
        self,
        *,
        cache: dict,
        df: pd.DataFrame,
        rbin_df: pd.DataFrame,
        name: str,
        auxiliary: AuxiliaryData,
        options: ExportOptions,
    ) -> None:
        if not options.enabled:
            return

        Path(options.output_dir).mkdir(parents=True, exist_ok=True)
        comment_json = self._comment(cache)
        save_csv = options.csv or (options.default_csv and not (options.html or options.json))

        if save_csv:
            self.status("Saving CSV. Please wait....")
            try:
                print_csv(
                    df,
                    rbin_df,
                    name,
                    options.output_dir,
                    comment_json,
                    auxiliary.file_usage,
                    auxiliary.thumbnails,
                )
            except Exception as exc:
                log.warning("Unable to save CSV: %s", exc)

        if options.html:
            self.status("Saving HTML. Please wait....")
            try:
                print_html(
                    df,
                    rbin_df,
                    name,
                    options.output_dir,
                    cache.get("Name"),
                    auxiliary.file_usage,
                    auxiliary.thumbnails,
                )
            except Exception as exc:
                log.warning("Unable to save HTML: %s", exc)

        if options.json:
            self.status("Saving JSON. Please wait....")
            try:
                print_json(
                    cache,
                    name,
                    auxiliary.file_usage_json,
                    auxiliary.thumbnails,
                    options.pretty,
                    options.output_dir,
                )
            except Exception as exc:
                log.warning("Unable to save JSON: %s", exc)

        self.write_manifest(options.output_dir)

    def write_manifest(self, output_dir: str) -> None:
        """Write the evidence manifest (inputs, SHA-256, verification) next to the exports."""
        try:
            get_ledger().write_manifest(output_dir, tool_version=VERSION)
            if wal_recovery_enabled():
                get_ledger().write_recovered_rows(output_dir)
        except OSError as exc:
            log.error("Unable to save evidence manifest: %s", exc)
