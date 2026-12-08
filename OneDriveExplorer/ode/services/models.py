from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Optional

import pandas as pd


StatusCallback = Callable[[str], None]
ProgressCallback = Callable[[Any, Any, str], None]
ResultCallback = Callable[["OneDriveResult", "AuxiliaryData"], None]
AuxiliaryCallback = Callable[["AuxiliaryResult"], None]
LogSourceCallback = Callable[[str, str], None]


def _noop_status(message: str) -> None:
    pass


def _noop_result(result: "OneDriveResult", auxiliary: "AuxiliaryData") -> None:
    pass


def _noop_auxiliary(event: "AuxiliaryResult") -> None:
    pass


def _noop_log_source(folder: str, name: str) -> None:
    pass


@dataclass(frozen=True)
class ParserUIContext:
    """Optional compatibility bridge for parsers that still expose GUI progress hooks.

    The shared workflow does not import Tkinter.  GUI callers may supply their
    progress bar and status label while CLI callers use the default context.
    """

    gui: bool = False
    progress_bar: Any = False
    value_label: Any = False
    progress_callback: ProgressCallback | None = None

    def kwargs(self) -> dict[str, Any]:
        if not self.gui and self.progress_callback is None:
            return {}
        kwargs: dict[str, Any] = {"gui": bool(self.gui or self.progress_callback)}
        if self.progress_bar is not False:
            kwargs["pb"] = self.progress_bar
        if self.value_label is not False:
            kwargs["value_label"] = self.value_label
        if self.progress_callback is not None:
            kwargs["progress_callback"] = self.progress_callback
        return kwargs


@dataclass
class AuxiliaryData:
    """Non-tree datasets that may accompany an export or UI result."""

    file_usage: pd.DataFrame = field(default_factory=pd.DataFrame)
    file_usage_json: Any = None
    thumbnails: pd.DataFrame = field(default_factory=pd.DataFrame)

    def copy(self) -> "AuxiliaryData":
        return AuxiliaryData(
            file_usage=self.file_usage.copy(),
            file_usage_json=self.file_usage_json,
            thumbnails=self.thumbnails.copy(),
        )

    @property
    def empty(self) -> bool:
        return self.file_usage.empty and self.thumbnails.empty and self.file_usage_json is None


@dataclass
class AuxiliaryResult:
    data: AuxiliaryData
    name: str = ""
    export: bool = True


@dataclass
class OneDriveResult:
    cache: dict[str, Any]
    df: pd.DataFrame
    rbin_df: pd.DataFrame
    name: str
    source: Any
    source_kind: str = "onedrive"
    account: Optional[str] = None

    @property
    def file_count(self) -> int:
        if self.df is None or self.df.empty or "Type" not in self.df.columns:
            return 0
        return int(self.df["Type"].isin(["File", "Document"]).sum())

    @property
    def folder_count(self) -> int:
        if self.df is None or self.df.empty or "Type" not in self.df.columns:
            return 0
        return int(self.df["Type"].value_counts().get("Folder", 0))

    @property
    def deleted_count(self) -> int:
        if self.rbin_df is None or self.rbin_df.empty:
            return 0
        return int(len(self.rbin_df))


@dataclass(frozen=True)
class WorkflowOptions:
    registry_hive: Any = False
    recycle_bin: Any = False
    legacy: bool = False
    parse_logs: bool = False
    ui: ParserUIContext = field(default_factory=ParserUIContext)


@dataclass
class WorkflowCallbacks:
    status: StatusCallback = _noop_status
    result: ResultCallback = _noop_result
    auxiliary: AuxiliaryCallback = _noop_auxiliary
    log_source: LogSourceCallback = _noop_log_source
