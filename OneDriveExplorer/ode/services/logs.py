from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import pandas as pd

from ode.parsers import parse_odl


log = logging.getLogger(__name__)

ODL_HEADERS = [
    "Profile",
    "Key_Type",
    "Log_Type",
    "Filename",
    "File_Index",
    "Timestamp",
    "One_Drive_Version",
    "OS_Version",
    "Code_File",
    # Legacy ODL CSVs used Flags. Keep it accepted for backward compatibility.
    "Flags",
    # Current ODL schema metadata.
    "source_code_line_number",
    "Event_ID",
    "Provider_GUID",
    "Schema_Match",
    "RAW_REMAINDER_HEX",
    "Function",
    "Context_Data",
    "Description",
    "Params",
    "Param1",
    "Param2",
    "Param3",
    "Param4",
    "Param5",
    "Param6",
    "Param7",
    "Param8",
    "Param9",
    "Param10",
    "Param11",
    "Param12",
    "Param13",
    "Param14",
    "Param15",
    "Param16",
    "Param17",
    "Param18",
    "Param19",
]


class ODLService:
    """Shared ODL folder/CSV loading and saving for CLI and GUI adapters."""

    def parse_folder(
        self,
        folder_name: str,
        profile_name: str,
        *,
        progress_bar: Any = False,
        value_label: Any = False,
        gui: bool = False,
        workers: int | None = None,
        parallel: bool | None = None,
        log_enabled: bool = False,
        log_sink: Any = None,
        log_level: int = logging.INFO,
        progress_callback: Any = None,
    ) -> pd.DataFrame:
        kwargs = {
            "gui": gui,
            "workers": workers,
            "parallel": parallel,
            "log_enabled": log_enabled,
            "log_level": log_level,
        }
        if gui:
            kwargs["pb"] = progress_bar
            kwargs["value_label"] = value_label
        if log_sink is not None:
            kwargs["log_sink"] = log_sink
        if progress_callback is not None:
            kwargs["progress_callback"] = progress_callback

        return parse_odl(folder_name, profile_name, **kwargs)

    def load_csv(self, filename: str) -> pd.DataFrame:
        dataframe = pd.read_csv(filename, dtype=str)
        invalid = list(set(dataframe.columns) - set(ODL_HEADERS))
        if invalid:
            log.error("%s not a valid ODL csv. Unexpected columns: %s", filename, invalid)
            return pd.DataFrame()
        return dataframe

    def save_csv(self, dataframe: pd.DataFrame, filename: str) -> None:
        Path(filename).parent.mkdir(parents=True, exist_ok=True)
        dataframe.to_csv(filename, escapechar="\\", index=False)
