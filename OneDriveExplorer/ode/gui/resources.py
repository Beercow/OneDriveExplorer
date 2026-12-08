"""Image/resource loading for the OneDriveExplorer desktop UI."""
from __future__ import annotations

from dataclasses import dataclass
from types import SimpleNamespace
from pathlib import Path
import tkinter as tk
from PIL import Image, ImageTk

from ode.views.tree import ResultImages


class AssetGroup(SimpleNamespace):
    """Attribute-accessible group of related image resources."""


@dataclass
class GUIResources:
    notebook_images: tuple
    menu: AssetGroup
    gui: AssetGroup
    files: AssetGroup
    folders: AssetGroup
    status: AssetGroup
    search: AssetGroup
    colors: AssetGroup
    colors_big: AssetGroup
    message_images: dict
    result_images: ResultImages
    folder_color: dict


def _photo(path: Path):
    return ImageTk.PhotoImage(Image.open(path))


def _pil(path: Path):
    return Image.open(path)


def _load_group(base: Path, mapping: dict[str, str], *, photo: bool) -> AssetGroup:
    loader = _photo if photo else _pil
    return AssetGroup(**{name: loader(base / rel) for name, rel in mapping.items()})


def load_resources(application_path: str) -> GUIResources:
    """Load all persistent Tk/Pillow images in one place.

    Keeping these references in a single bundle also prevents Tk images from
    being garbage-collected while widgets still use them.
    """
    base = Path(application_path) / "Images"

    notebook_images = (
        tk.PhotoImage("img_close", data='''
            R0lGODlhCwALAPcAAAAAAAAAMwAAZgAAmQAAzAAA/wArAAArMwArZgArmQArzAAr
            /wBVAABVMwBVZgBVmQBVzABV/wCAAACAMwCAZgCAmQCAzACA/wCqAACqMwCqZgCq
            mQCqzACq/wDVAADVMwDVZgDVmQDVzADV/wD/AAD/MwD/ZgD/mQD/zAD//zMAADMA
            MzMAZjMAmTMAzDMA/zMrADMrMzMrZjMrmTMrzDMr/zNVADNVMzNVZjNVmTNVzDNV
            /zOAADOAMzOAZjOAmTOAzDOA/zOqADOqMzOqZjOqmTOqzDOq/zPVADPVMzPVZjPV
            mTPVzDPV/zP/ADP/MzP/ZjP/mTP/zDP//2YAAGYAM2YAZmYAmWYAzGYA/2YrAGYr
            M2YrZmYrmWYrzGYr/2ZVAGZVM2ZVZmZVmWZVzGZV/2aAAGaAM2aAZmaAmWaAzGaA
            /2aqAGaqM2aqZmaqmWaqzGaq/2bVAGbVM2bVZmbVmWbVzGbV/2b/AGb/M2b/Zmb/
            mWb/zGb//5kAAJkAM5kAZpkAmZkAzJkA/5krAJkrM5krZpkrmZkrzJkr/5lVAJlV
            M5lVZplVmZlVzJlV/5mAAJmAM5mAZpmAmZmAzJmA/5mqAJmqM5mqZpmqmZmqzJmq
            /5nVAJnVM5nVZpnVmZnVzJnV/5n/AJn/M5n/Zpn/mZn/zJn//8wAAMwAM8wAZswA
            mcwAzMwA/8wrAMwrM8wrZswrmcwrzMwr/8xVAMxVM8xVZsxVmcxVzMxV/8yAAMyA
            M8yAZsyAmcyAzMyA/8yqAMyqM8yqZsyqmcyqzMyq/8zVAMzVM8zVZszVmczVzMzV
            /8z/AMz/M8z/Zsz/mcz/zMz///8AAP8AM/8AZv8Amf8AzP8A//8rAP8rM/8rZv8r
            mf8rzP8r//9VAP9VM/9VZv9Vmf9VzP9V//+AAP+AM/+AZv+Amf+AzP+A//+qAP+q
            M/+qZv+qmf+qzP+q///VAP/VM//VZv/Vmf/VzP/V////AP//M///Zv//mf//zP//
            /wAAAAAAAAAAAAAAACH5BAEAAPwALAAAAAALAAsAAAhTAIlN6jVwYCNJtyZNEkiw
            YK9GjHxN2rfPIMVJjAZS3Ndooy2FBDdSlASRYEiKjG6RbHRyI6NeGXttlInyJSOK
            DyXhZBQzIy+VtngS44nxoNFJAQEAOw
            '''),
        tk.PhotoImage("img_closeactive", data='''
            R0lGODlhCwALAPcAAAAAAAAAMwAAZgAAmQAAzAAA/wArAAArMwArZgArmQArzAAr
            /wBVAABVMwBVZgBVmQBVzABV/wCAAACAMwCAZgCAmQCAzACA/wCqAACqMwCqZgCq
            mQCqzACq/wDVAADVMwDVZgDVmQDVzADV/wD/AAD/MwD/ZgD/mQD/zAD//zMAADMA
            MzMAZjMAmTMAzDMA/zMrADMrMzMrZjMrmTMrzDMr/zNVADNVMzNVZjNVmTNVzDNV
            /zOAADOAMzOAZjOAmTOAzDOA/zOqADOqMzOqZjOqmTOqzDOq/zPVADPVMzPVZjPV
            mTPVzDPV/zP/ADP/MzP/ZjP/mTP/zDP//2YAAGYAM2YAZmYAmWYAzGYA/2YrAGYr
            M2YrZmYrmWYrzGYr/2ZVAGZVM2ZVZmZVmWZVzGZV/2aAAGaAM2aAZmaAmWaAzGaA
            /2aqAGaqM2aqZmaqmWaqzGaq/2bVAGbVM2bVZmbVmWbVzGbV/2b/AGb/M2b/Zmb/
            mWb/zGb//5kAAJkAM5kAZpkAmZkAzJkA/5krAJkrM5krZpkrmZkrzJkr/5lVAJlV
            M5lVZplVmZlVzJlV/5mAAJmAM5mAZpmAmZmAzJmA/5mqAJmqM5mqZpmqmZmqzJmq
            /5nVAJnVM5nVZpnVmZnVzJnV/5n/AJn/M5n/Zpn/mZn/zJn//8wAAMwAM8wAZswA
            mcwAzMwA/8wrAMwrM8wrZswrmcwrzMwr/8xVAMxVM8xVZsxVmcxVzMxV/8yAAMyA
            M8yAZsyAmcyAzMyA/8yqAMyqM8yqZsyqmcyqzMyq/8zVAMzVM8zVZszVmczVzMzV
            /8z/AMz/M8z/Zsz/mcz/zMz///8AAP8AM/8AZv8Amf8AzP8A//8rAP8rM/8rZv8r
            mf8rzP8r//9VAP9VM/9VZv9Vmf9VzP9V//+AAP+AM/+AZv+Amf+AzP+A//+qAP+q
            M/+qZv+qmf+qzP+q///VAP/VM//VZv/Vmf/VzP/V////AP//M///Zv//mf//zP//
            /wAAAAAAAAAAAAAAACH5BAEAAPwALAAAAAALAAsAAAhUAN21Y3fOnEFz4L61W7jw
            HEGD4Got3LcPIsWE5tpRrLjxmy1zBTdeNPfNYEiKB2uBMyhyHzuEKzeak/ntGziU
            DlHWLLnyoLlytc7VqvVtaNGi5gICADs
            '''),
        tk.PhotoImage("img_closepressed", data='''
            R0lGODlhCwALAPcAAAAAAAAAMwAAZgAAmQAAzAAA/wArAAArMwArZgArmQArzAAr
            /wBVAABVMwBVZgBVmQBVzABV/wCAAACAMwCAZgCAmQCAzACA/wCqAACqMwCqZgCq
            mQCqzACq/wDVAADVMwDVZgDVmQDVzADV/wD/AAD/MwD/ZgD/mQD/zAD//zMAADMA
            MzMAZjMAmTMAzDMA/zMrADMrMzMrZjMrmTMrzDMr/zNVADNVMzNVZjNVmTNVzDNV
            /zOAADOAMzOAZjOAmTOAzDOA/zOqADOqMzOqZjOqmTOqzDOq/zPVADPVMzPVZjPV
            mTPVzDPV/zP/ADP/MzP/ZjP/mTP/zDP//2YAAGYAM2YAZmYAmWYAzGYA/2YrAGYr
            M2YrZmYrmWYrzGYr/2ZVAGZVM2ZVZmZVmWZVzGZV/2aAAGaAM2aAZmaAmWaAzGaA
            /2aqAGaqM2aqZmaqmWaqzGaq/2bVAGbVM2bVZmbVmWbVzGbV/2b/AGb/M2b/Zmb/
            mWb/zGb//5kAAJkAM5kAZpkAmZkAzJkA/5krAJkrM5krZpkrmZkrzJkr/5lVAJlV
            M5lVZplVmZlVzJlV/5mAAJmAM5mAZpmAmZmAzJmA/5mqAJmqM5mqZpmqmZmqzJmq
            /5nVAJnVM5nVZpnVmZnVzJnV/5n/AJn/M5n/Zpn/mZn/zJn//8wAAMwAM8wAZswA
            mcwAzMwA/8wrAMwrM8wrZswrmcwrzMwr/8xVAMxVM8xVZsxVmcxVzMxV/8yAAMyA
            M8yAZsyAmcyAzMyA/8yqAMyqM8yqZsyqmcyqzMyq/8zVAMzVM8zVZszVmczVzMzV
            /8z/AMz/M8z/Zsz/mcz/zMz///8AAP8AM/8AZv8Amf8AzP8A//8rAP8rM/8rZv8r
            mf8rzP8r//9VAP9VM/9VZv9Vmf9VzP9V//+AAP+AM/+AZv+Amf+AzP+A//+qAP+q
            M/+qZv+qmf+qzP+q///VAP/VM//VZv/Vmf/VzP/V////AP//M///Zv//mf//zP//
            /wAAAAAAAAAAAAAAACH5BAEAAPwALAAAAAALAAsAAAhqACVR0aKlEKGDBnkVJPSK
            0KJXtCC+0kJoWLtCrlwNG7bIFaFC7YS1q9jOHESDGs8NYzfslaKGhWgVYnnOVa2I
            DAm1G3ZO2LBaEAnVGmZumMZ2vGrVMshSIstaHoHajAj1Jq+GtYTGBMorIAA7
            '''),
        tk.PhotoImage("img_blank", data='''
            iVBORw0KGgoAAAANSUhEUgAAABAAAAAQCAYAAAAf8/9hAAAAAXNSR0IArs4c6QAA
            AARnQU1BAACxjwv8YQUAAAAJcEhZcwAADsMAAA7DAcdvqGQAAAATSURBVDhPYxgF
            o2AUjAIwYGAAAAQQAAGnRHxjAAAAAElFTkSuQmCC
            ''')
        )

    menu = _load_group(base / "menu", {
        "live": "computer_desktop.png",
        "ods": "cloud_cyan.png",
        "project": "tables.png",
        "save_as": "floppy_35inch_black.png",
        "exit": "no.png",
        "profile": "profile.png",
        "json": "file_yellow_hierarchy1_expanded.png",
        "csv": "table.png",
        "unload_all": "delete_red.png",
        "open_folder": "directory_open.png",
        "load_project": "table_new.png",
        "save": "floppy_35inch_green.png",
        "unload_project": "table_delete.png",
        "png": "PNG-16.png",
        "pdf": "PDF-16.png",
        "font": "format_normal.png",
        "skin": "skin.png",
        "github_sync": "arrow_plain_green_S.png",
        "preferences": "controls.png",
        "messages": "language_blue.png",
        "cstructs": "table_column.png",
        "help": "question_small.png",
        "ode_small": "ode_small.png",
        "saved": "saved.png",
        "load_individual": "files_yellow_combine.png",
    }, photo=True)

    gui = _load_group(base / "gui", {
        "search": "magnifier.png",
        "root_drive": "hdd.png",
        "deleted": "file_yellow_trashcan.png",
        "tenant_sync": "Icon59.png",
        "vault_closed": "Icon109.png",
        "vault_open": "Icon114.png",
        "message_error": "error_small.png",
        "message_info": "info_small.png",
        "message_investigate": "lightbulb_lit.png",
        "message_warning": "warning.png",
        "info": "info.png",
        "error": "error.png",
        "sort_asc": "table_sort_asc.png",
        "sort_desc": "table_sort_desc.png",
        "registry": "registry.png",
        "trash": "trashcan.png",
        "ode": "ode.png",
        "metadata": "tools.png",
        "od_info": "information.png",
        "calendar": "calendar.png",
        "chat": "chat-bubble.png",
        "onedrive": "onedrive.png",
        "email": "email.png",
        "note": "note.png",
        "sharepoint": "sharepoint.png",
    }, photo=True)

    popup = _load_group(base / "popup", {
        "od_folder": "Icon11.ico",
        "od_p_folder": "Icon282.ico",
    }, photo=True)
    gui.od_folder = popup.od_folder
    gui.od_p_folder = popup.od_p_folder

    files = _load_group(base / "files", {
        "file": "file_yellow.png",
        "file_deleted": "file_yellow_delete.png",
        "not_sync_file": "not_sync_file.png",
        "not_link_file": "not_link_file.png",
    }, photo=True)

    folders_photo = _load_group(base / "folders", {
        "directory": "directory_closed.png",
        "link_directory": "67.png",
        "sync_directory": "sync_directory.png",
    }, photo=True)
    folders_raw = _load_group(base / "folders", {
        "dir": "directory.png",
        "link": "link.png",
        "not_link": "not_link.png",
        "sync": "sync.png",
        "not_sync": "not_sync.png",
        "unknown": "unknown.png",
    }, photo=False)
    folders = AssetGroup(**vars(folders_photo), **vars(folders_raw))

    colors = AssetGroup(**{f"f_{i}": _pil(base / "colors" / f"{i}.png") for i in range(1, 16)})
    colors_big = AssetGroup(**{f"f_{i}": _pil(base / "colors" / f"{i}_big.png") for i in range(1, 16)})

    status = _load_group(base / "status", {
        "online": "online.png",
        "online_link": "online-link.png",
        "online_not_link": "online_not_link.png",
        "online_sync": "online_sync.png",
        "online_not_sync": "online_not_sync.png",
        "excluded": "excluded.png",
        "available": "available.png",
        "available_offline": "available_offline.png",
        "always_available": "always_available.png",
        "shared": "shared.png",
        "locked": "locked.png",
    }, photo=False)

    search = _load_group(base / "search", {
        "hdd_big": "hdd.png",
        "cloud_big": "cloud_big.png",
        "cloud_p_big": "cloud_p_big.png",
        "building_big": "building_big.png",
        "directory_big": "directory_big.png",
        "vault_big": "vault_big.png",
        "vault_open_big": "vault_open_big.png",
        "file_yellow_big": "file_yellow_big.png",
        "file_del_big": "file_yellow_delete_big.png",
        "link_big": "link_big.png",
        "not_link_big": "not_link_big.png",
        "sync_big": "sync_big.png",
        "not_sync_big": "not_sync_big.png",
        "online_big": "online_big.png",
        "online_not_sync_big": "online_not_sync_big.png",
        "online_not_link_big": "online_not_link_big.png",
        "available_big": "available_big.png",
        "available_offline_big": "available_offline_big.png",
        "always_available_big": "always_available_big.png",
        "excluded_big": "excluded_big.png",
        "shared_big": "shared_big.png",
        "locked_big": "locked_big.png",
        "unknown_big": "unknown_big.png",
    }, photo=False)

    message_images = {
        "INFO": gui.message_info,
        "INVESTIGATE": gui.message_investigate,
        "WARNING": gui.message_warning,
        "ERROR": gui.message_error,
    }

    result_images = ResultImages(
        hdd_big=search.hdd_big,
        cloud_big=search.cloud_big,
        cloud_p_big=search.cloud_p_big,
        building_big=search.building_big,
        directory_big=search.directory_big,
        vault_big=search.vault_big,
        vault_open_big=search.vault_open_big,
        link_big=search.link_big,
        file_del_big=search.file_del_big,
        file_yellow_big=search.file_yellow_big,
        available_big=search.available_big,
        excluded_big=search.excluded_big,
        online_not_sync_big=search.online_not_sync_big,
        online_not_link_big=search.online_not_link_big,
        online_big=search.online_big,
        sync_big=search.sync_big,
        not_sync_big=search.not_sync_big,
        not_link_big=search.not_link_big,
        unknown_big=search.unknown_big,
        always_available_big=search.always_available_big,
        available_offline_big=search.available_offline_big,
        shared_big=search.shared_big,
        locked_big=search.locked_big,
        **{f"f_{i}_big": getattr(colors_big, f"f_{i}") for i in range(1, 16)},
        od_folder=gui.od_folder,
        od_p_folder=gui.od_p_folder,
        tenant_sync=gui.tenant_sync,
    )

    folder_color = {i: getattr(colors, f"f_{i}") for i in range(1, 16)}

    return GUIResources(
        notebook_images=notebook_images,
        menu=menu,
        gui=gui,
        files=files,
        folders=folders,
        status=status,
        search=search,
        colors=colors,
        colors_big=colors_big,
        message_images=message_images,
        result_images=result_images,
        folder_color=folder_color,
    )
