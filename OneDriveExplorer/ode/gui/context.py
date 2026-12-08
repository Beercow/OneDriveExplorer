"""Application context for the OneDriveExplorer desktop UI.

The GUI used to communicate through hundreds of module-level globals.  The
context is now the explicit dependency container for mutable application state,
widgets, resources, controllers, and shared services.  GUI modules should
depend on :class:`GUIContext` or on narrowly scoped dependencies derived from it.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any
import threading


@dataclass
class GUIState:
    """Mutable user/session state that is not a Tk widget."""

    recycle_bin_items: list[Any] = field(default_factory=list)
    user_logs: dict[str, Any] = field(default_factory=dict)
    image_cache: dict[str, Any] = field(default_factory=dict)
    registry_hive: str = ""
    recycle_bin: str = ""
    project_name: str | None = None
    current_selection: str = ""
    stop_event: threading.Event = field(default_factory=threading.Event)
    delay: Any = None
    cstruct_df: Any = ""
    cstruct_loading: bool = False
    cstruct_ready: bool = False
    file_items: defaultdict[str, list[Any]] = field(
        default_factory=lambda: defaultdict(list)
    )
    thumbnail_dataframes: dict[str, Any] = field(default_factory=dict)
    folder_type: list[Any] = field(default_factory=list)
    dragging_sash: bool = False
    sync_message: Any = None


@dataclass
class GUIRuntime:
    """Runtime values derived while the Tk workspace is composed."""

    version: str = ""
    root: Any = None
    style: Any = None
    default_font: Any = None
    font: Any = None
    sel_bg: Any = None
    bg: Any = None
    bgf: Any = None
    fgf: Any = None
    message_bind_id: Any = None


@dataclass
class GUIManagers:
    """Controllers and workflow managers owned by the GUI composition root."""

    theme: Any = None
    search: Any = None
    tree: Any = None
    tree_builder: Any = None
    font: Any = None
    ui_state: Any = None
    events: Any = None
    popup: Any = None
    file: Any = None
    notebook: Any = None
    tasks: Any = None
    dispatcher: Any = None
    progress: Any = None
    tooltips: Any = None
    imports: Any = None
    logs: Any = None
    project: Any = None


@dataclass
class GUIServices:
    """Non-visual helpers used by the desktop front end."""

    fus: Any = None
    od_thumbnails: Any = None
    save_project: Any = None
    snapshot_project: Any = None
    snapshot_project_steps: Any = None
    load_project: Any = None
    load_images: Any = None


@dataclass
class GUIContext:
    """Explicit dependency graph for the desktop application."""

    application_path: str
    error_log_path: str
    menu_data: dict[str, Any]
    log_capture_string: Any
    state: GUIState = field(default_factory=GUIState)

    # Namespaces are populated by the composition stages.  They deliberately
    # group unlike concerns rather than flattening them into module globals.
    runtime: GUIRuntime = field(default_factory=GUIRuntime)
    resources: Any = None
    widgets: Any = None
    menus: Any = None
    managers: GUIManagers = field(default_factory=GUIManagers)
    services: GUIServices = field(default_factory=GUIServices)

    def require_widgets(self):
        if self.widgets is None:
            raise RuntimeError("GUI workspace has not been constructed yet")
        return self.widgets

    def require_resources(self):
        if self.resources is None:
            raise RuntimeError("GUI resources have not been loaded yet")
        return self.resources
