"""Small path helpers for OneDrive artifacts that may use mixed separators.

OneDriveExplorer frequently receives Windows paths from Tk, os.walk, exported
profiles, and forensic images.  Those sources can contain either ``\\`` or ``/``
even when the program is running on Windows.  Keep separator normalization in
one place instead of open-coding ``split('\\\\')`` throughout the project.
"""
from __future__ import annotations

from pathlib import PureWindowsPath
from typing import Any


def windows_path(value: Any) -> PureWindowsPath:
    return PureWindowsPath(str(value).replace("/", "\\"))


def windows_name(value: Any) -> str:
    """Return the final path component using Windows path semantics."""
    return windows_path(value).name


def windows_parent_name(value: Any) -> str:
    """Return the immediate parent folder using Windows path semantics."""
    return windows_path(value).parent.name
