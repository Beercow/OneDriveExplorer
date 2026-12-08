"""Process/bootstrap concerns for the OneDriveExplorer desktop application."""
from __future__ import annotations

from dataclasses import dataclass
import ctypes
import io
import json
import logging
import os
from pathlib import Path
import sys
import threading
import time
import warnings

import pandas as pd
from cerberus import Validator

from ode.app_meta import install_investigate_level
from ode.utils import schema


DEFAULT_SETTINGS = {
    "theme": "vista",
    "json": False,
    "pretty": False,
    "csv": False,
    "html": False,
    "path": ".",
    "hive": False,
    "odl": False,
    "odl_cor": False,
    "odl_save": False,
    "odl_workers": 0,
    "odl_parallel": "auto",
    "legacy": False,
    "font": None,
    "Date_created": True,
    "Date_accessed": True,
    "Date_modified": True,
    "Size": True,
}


@dataclass(frozen=True)
class WinAPI:
    set_window_pos: object
    set_window_long: object
    get_window_long: object
    get_parent: object
    gwl_style: int = -16
    ws_minimizebox: int = 131072
    ws_maximizebox: int = 65536


@dataclass
class GUIBootstrap:
    application_path: str
    error_log_path: str
    menu_data: dict
    log_capture_string: io.StringIO
    winapi: WinAPI
    splash: object | None = None


def _configure_process():
    warnings.filterwarnings("ignore", category=UserWarning)
    warnings.simplefilter(action="ignore", category=FutureWarning)
    pd.set_option("future.no_silent_downcasting", True)
    install_investigate_level()


def _configure_logging() -> io.StringIO:
    capture = io.StringIO()
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s, %(levelname)s, %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        handlers=[logging.StreamHandler(capture)],
        force=True,
    )
    return capture


def _load_settings(path: str = "ode.settings") -> dict:
    validator = Validator()
    if os.path.isfile(path):
        with open(path, "r", encoding="utf-8") as handle:
            loaded = json.load(handle)
        # Merge new defaults before validation so upgrades do not discard an
        # existing user's preferences just because a setting was added.
        data = dict(DEFAULT_SETTINGS)
        data.update(loaded)
        if validator.validate(data, schema.menu_data):
            return data
        logging.error("%s is not valid. %s", path, validator.errors)

    logging.info("Creating ode.settings file.")
    data = dict(DEFAULT_SETTINGS)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(data, handle)
    return data


def _start_splash():
    if not getattr(sys, "frozen", False):
        return None
    import pyi_splash

    def splash_loop():
        count = 0
        direction = "right"
        while pyi_splash.is_alive():
            move = " " * count
            pyi_splash.update_text(f"{move}\u2588\u2588")
            if direction == "right":
                if len(move) < 97:
                    count += 1
                else:
                    direction = "left"
            else:
                if move:
                    count -= 1
                else:
                    direction = "right"
            time.sleep(0.05)

    threading.Thread(target=splash_loop, daemon=True).start()
    return pyi_splash


def _paths() -> tuple[str, str]:
    if getattr(sys, "frozen", False):
        return sys._MEIPASS, os.path.dirname(sys.executable)
    application_path = str(Path(__file__).resolve().parents[2])
    return application_path, application_path


def _winapi() -> WinAPI:
    # OneDriveExplorer is a Windows application. Keeping this lookup here makes
    # the rest of the GUI package importable for architecture/static tests.
    try:
        shcore = ctypes.windll.shcore
        user32 = ctypes.windll.user32
        shcore.SetProcessDpiAwareness(2)
        return WinAPI(
            set_window_pos=user32.SetWindowPos,
            set_window_long=user32.SetWindowLongPtrW,
            get_window_long=user32.GetWindowLongPtrW,
            get_parent=user32.GetParent,
        )
    except Exception:
        return WinAPI(None, None, None, None)


def bootstrap_gui(settings_path: str = "ode.settings") -> GUIBootstrap:
    """Initialize process-level GUI concerns in one explicit startup step."""
    _configure_process()
    capture = _configure_logging()
    application_path, error_log_path = _paths()
    splash = _start_splash()
    menu_data = _load_settings(settings_path)
    return GUIBootstrap(
        application_path=application_path,
        error_log_path=error_log_path,
        menu_data=menu_data,
        log_capture_string=capture,
        winapi=_winapi(),
        splash=splash,
    )
