"""Application controllers and workflows.

Controllers coordinate application state and UI behavior but are intentionally
kept outside :mod:`ode.views` so the views package stays focused on widgets.
"""

from .events import EventManager
from .fonts import FontManager
from .imports import ImportCallbacks, ImportData, ImportManager, ImportWidgets
from .logs import LogManager, LogWidgets
from .project import ProjectCallbacks, ProjectData, ProjectManager, ProjectWidgets
from .search import SearchManager
from .theme import ThemeManager
from .tree_builder import TreeBuilder
from .tree_manager import TreeManager
from .ui_state import UIStateManager
from .file_manager import FileManager, build_file_manager_dependencies

__all__ = [
    "EventManager", "FontManager",
    "ImportCallbacks", "ImportData", "ImportManager", "ImportWidgets",
    "LogManager", "LogWidgets",
    "ProjectCallbacks", "ProjectData", "ProjectManager", "ProjectWidgets",
    "SearchManager", "ThemeManager", "TreeBuilder", "TreeManager",
    "UIStateManager", "FileManager", "build_file_manager_dependencies",
]
