"""Menu construction for the OneDriveExplorer desktop UI."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any
import tkinter as tk


@dataclass
class GUIMenus:
    file: Any
    onedrive: Any
    imports: Any
    odl: Any
    project: Any
    export: Any
    options: Any
    themes: Any
    view: Any
    help: Any


def create_menu_shells(workspace) -> GUIMenus:
    """Create the menu hierarchy without attaching application commands."""
    file_menu = tk.Menu(workspace.menubar, tearoff=0)
    odsmenu = tk.Menu(file_menu, tearoff=0)
    importmenu = tk.Menu(odsmenu, tearoff=0)
    odlmenu = tk.Menu(file_menu, tearoff=0)
    projmenu = tk.Menu(file_menu, tearoff=0)
    exportmenu = tk.Menu(file_menu, tearoff=0)
    options_menu = tk.Menu(workspace.menubar, tearoff=0)
    submenu = tk.Menu(options_menu, tearoff=0)
    view_menu = tk.Menu(workspace.menubar, tearoff=0)
    help_menu = tk.Menu(workspace.menubar, tearoff=0)

    return GUIMenus(
        file=file_menu,
        onedrive=odsmenu,
        imports=importmenu,
        odl=odlmenu,
        project=projmenu,
        export=exportmenu,
        options=options_menu,
        themes=submenu,
        view=view_menu,
        help=help_menu,
    )
