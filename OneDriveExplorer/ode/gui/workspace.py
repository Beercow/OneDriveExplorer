"""Construction of the main OneDriveExplorer desktop workspace."""
from __future__ import annotations
from dataclasses import dataclass
from functools import partial
from typing import Any, Callable
import tkinter as tk
from tkinter import ttk
from ttkthemes import ThemedTk
from ode.controllers import FileManager, build_file_manager_dependencies
from ode.helpers import ScrollableNotebookpatch, pandastablepatch
from ode.views import Breadcrumb, FileUsageFrame, QuitDialog
from ode.views.components import (
    DetailsFrame,
    EntryManager,
    HighlightableTextBox,
    LabelSeparator,
    NotebookManager,
    PopupManager,
    PopupTreeImages,
    TreeviewHeaderWidget,
)
from ode.views.tree import CreateImage
from ode.views.panels.log_table import LogTablePanel
from .context import GUIContext
from .resources import GUIResources
@dataclass
class WorkspaceCallbacks:
    clear_search: Callable
    thread_search: Callable
    sync_message: Callable
    thread_del_folder: Callable
    notebook_tab_closed: Callable
    font_changed: Callable
@dataclass
class GUIWorkspace:
    root: Any
    style: Any
    default_font: str
    font: list[str]
    sel_bg: Any
    bg: Any
    bgf: Any
    fgf: Any
    menubar: Any
    outer_frame: Any
    main_frame: Any
    bottom_frame: Any
    selector_frame: Any
    file_usage_frame: Any
    od_info_btn: Any
    od_btn: Any
    email_btn: Any
    t_meeting_btn: Any
    event_btn: Any
    chat_btn: Any
    notes_btn: Any
    sp_btn: Any
    separator: Any
    pwv: Any
    tv_frame: Any
    tv_inner_frame: Any
    info_frame: Any
    pwh: Any
    tv_pane_frame: Any
    treeview_widget: Any
    tv: Any
    breadcrumb: Any
    find_frame: Any
    search_entry: Any
    search_button: Any
    entry_manager: Any
    sep: Any
    scrollbv: Any
    scrollbh: Any
    value_label: Any
    progress_bar: Any
    message: Any
    details_frame: Any
    details: Any
    result_frame: Any
    tvr: Any
    rscrollbv: Any
    info_notebook: Any
    info_frame_log: Any
    popup_manager: Any
    file_manager: Any
    notebook_manager: Any
    left_arrow: Any
    right_arrow: Any
    tab_notebook: Any
    handle: Any

def split_font_value(font: str) -> list[str]:
    parts: list[str] = []
    bracket_level = 0
    current: list[str] = []
    for char in font + " ":
        if char == " " and bracket_level == 0:
            parts.append("".join(current))
            current = []
        else:
            if char == "{":
                bracket_level += 1
            elif char == "}":
                bracket_level -= 1
            current.append(char)
    if len(parts) == 2:
        parts.append("")
    return parts


def _treeview_fixed_map(style, option):
    style.layout(
        "Treeview.Item",
        [
            ("Treeitem.padding", {
                "sticky": "nswe",
                "children": [
                    ("Treeitem.indicator", {"side": "left", "sticky": ""}),
                    ("Treeitem.image", {"side": "left", "sticky": ""}),
                    ("Treeitem.text", {"side": "left", "sticky": ""}),
                ],
            })
        ],
    )
    style.layout("Treeview", [("Treeview.treearea", {"sticky": "nswe"})])
    return [
        item for item in style.map("Treeview", query_opt=option)
        if item[:2] != ("!disabled", "!selected")
    ]


def create_root(ctx: GUIContext, callbacks: WorkspaceCallbacks):
    """Create the root window and style before any Tk image resources."""
    root = ThemedTk(gif_override=True)
    ttk.Style().theme_use(ctx.menu_data["theme"])
    root.title(f"OneDriveExplorer v{ctx.runtime.version}")
    root.iconbitmap(str(ctx.application_path + "/Images/ode.ico"))
    root.geometry("1440x880")
    root.minsize(40, 40)
    root.protocol(
        "WM_DELETE_WINDOW",
        lambda: QuitDialog(root, ctx.application_path, ctx.state.sync_message),
    )

    default_font = str(ctx.menu_data["font"])
    pandastablepatch.root = root
    pandastablepatch.default_font = default_font
    pandastablepatch.application_path = ctx.application_path
    root.tk.call(
        "tk",
        "fontchooser",
        "configure",
        "-font",
        default_font,
        "-command",
        root.register(callbacks.font_changed),
    )

    style = ttk.Style()
    font = split_font_value(default_font)
    style.configure("Result.Treeview", rowheight=40)
    style.map(
        "Treeview",
        foreground=_treeview_fixed_map(style, "foreground"),
        background=_treeview_fixed_map(style, "background"),
    )
    style.configure("Disabled.TEntry", foreground="gray", fieldbackground="#bbbbbb")

    sel_bg = style.lookup("Treeview", "background", state=["selected"])
    bg = style.lookup("TFrame", "background")
    bgf = style.lookup("Treeview", "background")
    fgf = style.lookup("Treeview", "foreground") or "black"

    ctx.runtime.root = root
    ctx.runtime.style = style
    ctx.runtime.default_font = default_font
    ctx.runtime.font = font
    ctx.runtime.sel_bg = sel_bg
    ctx.runtime.bg = bg
    ctx.runtime.bgf = bgf
    ctx.runtime.fgf = fgf
    return root


def build_workspace(
    ctx: GUIContext,
    resources: GUIResources,
    callbacks: WorkspaceCallbacks,
) -> GUIWorkspace:
    """Build the widget tree; no menus, bindings, parsing, or project workflows."""
    root = ctx.runtime.root
    style = ctx.runtime.style
    default_font = ctx.runtime.default_font
    font = ctx.runtime.font
    sel_bg = ctx.runtime.sel_bg
    bg = ctx.runtime.bg
    bgf = ctx.runtime.bgf
    fgf = ctx.runtime.fgf

    pandastablepatch.asc_img = resources.gui.sort_asc
    pandastablepatch.desc_img = resources.gui.sort_desc

    notebook_manager = NotebookManager(
        root=root,
        style=style,
        on_tab_close=callbacks.notebook_tab_closed,
    )

    root.grid_rowconfigure(0, weight=1)
    root.grid_columnconfigure(0, weight=1)

    menubar = tk.Menu(root)
    root.config(menu=menubar)

    outer_frame = ttk.Frame(root)
    main_frame = ttk.Frame(outer_frame, relief="groove", padding=5)
    bottom_frame = ttk.Frame(main_frame)
    selector_frame = ttk.Frame(outer_frame)

    outer_frame.grid(row=0, column=0, sticky="nsew")
    main_frame.grid(row=0, column=1, sticky="nsew", padx=5, pady=5)
    selector_frame.grid(row=0, column=0, sticky="nsew", padx=(5, 0), pady=5)
    bottom_frame.grid(row=1, column=0, pady=(5, 0), sticky="nsew")

    outer_frame.grid_rowconfigure(0, weight=1)
    outer_frame.grid_columnconfigure(1, weight=1)
    main_frame.grid_rowconfigure(0, weight=1)
    main_frame.grid_columnconfigure(0, weight=1)
    bottom_frame.grid_rowconfigure(0, weight=1)
    bottom_frame.grid_columnconfigure(0, weight=1)

    file_usage_frame = FileUsageFrame(outer_frame, padding=5, relief="groove")
    od_info_btn = ttk.Label(selector_frame, text="Info...", image=resources.gui.od_info, compound="top")
    od_btn = ttk.Label(selector_frame, text="OneDrive", image=resources.gui.onedrive, compound="top")
    email_btn = ttk.Label(selector_frame, text="Email", image=resources.gui.email, compound="top")
    t_meeting_btn = ttk.Label(selector_frame, text="Meeting", image=resources.gui.calendar, compound="top")
    event_btn = ttk.Label(selector_frame, text="Events", image=resources.gui.calendar, compound="top")
    chat_btn = ttk.Label(selector_frame, text="Chat", image=resources.gui.chat, compound="top")
    notes_btn = ttk.Label(selector_frame, text="Notes", image=resources.gui.note, compound="top")
    sp_btn = ttk.Label(selector_frame, text="SharePoint", image=resources.gui.sharepoint, compound="top")

    for row, label in enumerate(
        (od_btn, email_btn, t_meeting_btn, event_btn, chat_btn, notes_btn, sp_btn),
        start=1,
    ):
        label.grid(row=row, column=1, sticky="ew")

    for label in (
        od_info_btn,
        od_btn,
        email_btn,
        t_meeting_btn,
        event_btn,
        chat_btn,
        notes_btn,
        sp_btn,
    ):
        label.config(
            state="disable",
            style=f'{label.cget("text")}Hover.TLabel',
            anchor="center",
            padding=5,
        )

    separator = tk.Frame(selector_frame, width=3, bg=sel_bg)

    pwv = tk.PanedWindow(main_frame, orient=tk.VERTICAL, background=bg, sashwidth=6)
    tv_frame = ScrollableNotebookpatch.MyScrollableNotebook(
        main_frame,
        wheelscroll=True,
        style="CustomNotebook",
    )
    tv_frame.enable_traversal()
    tv_inner_frame = ttk.Frame(tv_frame)
    info_frame = ttk.Frame(tv_frame)
    tv_frame.add(tv_inner_frame, text="OneDrive Folders  ")

    handle = tk.Frame(root, bg="black", cursor="sb_h_double_arrow")
    pwh = tk.PanedWindow(
        tv_inner_frame,
        orient=tk.HORIZONTAL,
        background=bgf,
        sashwidth=6,
        showhandle=False,
    )
    tv_pane_frame = tk.Frame(pwh, background=bgf)

    treeview_widget = TreeviewHeaderWidget(tv_pane_frame, columns=[" Path"])
    tv = ttk.Treeview(
        tv_pane_frame,
        show="tree",
        selectmode="browse",
        takefocus="false",
    )
    tv.heading("#0", text=" Path", anchor="w")
    tv.column("#0", minwidth=40, width=250, stretch=True, anchor="w")

    breadcrumb = Breadcrumb(tv_inner_frame, tv, root, style, callbacks.clear_search)
    find_frame = ttk.Frame(tv_inner_frame)
    find_frame.grid_columnconfigure(0, weight=1)
    search_entry = ttk.Entry(find_frame, width=30, exportselection=0)
    search_button = ttk.Button(
        find_frame,
        image=resources.gui.search,
        takefocus=False,
        command=lambda: [callbacks.thread_search(), callbacks.sync_message(root)],
    )
    search_entry.configure(state="disabled", cursor="arrow")
    search_button.configure(state="disabled")

    entry_manager = EntryManager(
        style=style,
        search_entry=search_entry,
        clear_search=callbacks.clear_search,
    )

    sep = ttk.Separator(tv_inner_frame, orient=tk.HORIZONTAL)
    scrollbv = ttk.Scrollbar(tv_pane_frame, orient="vertical", command=tv.yview)
    scrollbh = ttk.Scrollbar(tv_pane_frame, orient="horizontal", command=tv.xview)

    value_label = ttk.Label(bottom_frame, text="")
    progress_bar = ttk.Progressbar(
        bottom_frame,
        orient="horizontal",
        length=160,
        mode="determinate",
    )
    sl = ttk.Separator(bottom_frame, orient="vertical")
    message = ttk.Label(bottom_frame, text=0, background="red", anchor="center", width=3)
    sr = ttk.Separator(bottom_frame, orient="vertical")
    sg = ttk.Sizegrip(bottom_frame)

    details_frame = DetailsFrame(
        pwh,
        style,
        partial(LabelSeparator, style=style, font_provider=lambda: ctx.runtime.default_font),
        partial(
            HighlightableTextBox,
            style=style,
            selection_background_provider=lambda: details["selectbackground"],
            clipboard_root=root,
        ),
        lambda: ctx.runtime.default_font,
    )
    tab1 = details_frame.add_tab("Details")
    details = details_frame.add_textbox(tab1)
    details.configure(
        font=default_font,
        background=bgf,
        foreground=fgf,
        relief="flat",
        undo=False,
        spacing3=3,
        width=50,
        padx=10,
        pady=10,
        state="disable",
    )
    details.tag_configure("red", foreground="red")
    tv.configure(yscrollcommand=scrollbv.set, xscrollcommand=scrollbh.set)
    tv.tag_configure("yellow", background="yellow", foreground="black")
    tv.tag_configure("red", foreground="red")

    tv_pane_frame.grid_rowconfigure(1, weight=1)
    tv_pane_frame.grid_columnconfigure(0, weight=1)
    details_frame.grid_rowconfigure(0, weight=1)
    details_frame.grid_columnconfigure(0, weight=1)
    tv_inner_frame.grid_rowconfigure(2, weight=1)
    tv_inner_frame.grid_columnconfigure(0, weight=1)

    result_frame = ttk.Frame(pwh)
    result_frame.grid_rowconfigure(0, weight=1)
    result_frame.grid_columnconfigure(0, weight=1)
    tvr = ttk.Treeview(
        result_frame,
        columns=("_"),
        selectmode="browse",
        takefocus="false",
        show="tree",
        style="Result.Treeview",
    )
    tvr.heading("#0", text="", anchor="w")
    tvr.heading("_", text="", anchor="w")
    tvr.column("_", stretch=False)
    tvr.grid(row=0, column=0, sticky="nsew")
    tvr.tag_configure("red", foreground="red")
    rscrollbv = ttk.Scrollbar(result_frame, orient="vertical", command=tvr.yview)
    tvr.configure(yscrollcommand=rscrollbv.set)

    info_notebook = ttk.Notebook()
    info_frame_log = ttk.Frame(info_notebook)
    info_notebook.add(info_frame_log, text="Log Entries")

    pwv.add(tv_frame, minsize=100)
    pwv.add(info_notebook, minsize=100)

    popup_tree_images = PopupTreeImages(
        root_drive=resources.gui.root_drive,
        deleted=resources.gui.deleted,
        tenant_sync=resources.gui.tenant_sync,
        od_folder=resources.gui.od_folder,
    )
    popup_manager = PopupManager(
        root,
        tv,
        details,
        info_frame_log,
        ctx.application_path,
        popup_tree_images,
        callbacks.thread_del_folder,
    )

    file_manager = FileManager(
        tv,
        pwh,
        ctx.state.current_selection,
        handle,
        dependencies=build_file_manager_dependencies(
            configuration={"style": style, "menu_data": ctx.menu_data},
            breadcrumb=breadcrumb,
            treeview_components={
                "popup_manager": popup_manager,
                "file_items": ctx.state.file_items,
                "panes": pwh,
                "clear_search": callbacks.clear_search,
            },
            ui_components={
                "root": root,
                "info_frame": info_frame_log,
                "info_notebook": info_notebook,
                "details": details,
                "details_frame": details_frame,
            },
            services={
                "stop_event": ctx.state.stop_event,
                "image_cache": ctx.state.image_cache,
                "create_image": CreateImage,
                "table_class": pandastablepatch.MyTable,
                "log_panel_class": LogTablePanel,
                "user_logs": ctx.state.user_logs,
            },
            navigation_images={
                "available_img": resources.status.available,
                "excluded_img": resources.status.excluded,
                "online_not_sync_img": resources.status.online_not_sync,
                "online_not_link_img": resources.status.online_not_link,
                "online_img": resources.status.online,
                "online_sync_img": resources.status.online_sync,
                "always_available_img": resources.status.always_available,
                "available_offline_img": resources.status.available_offline,
                "link_directory_img": resources.folders.link_directory,
                "online_link_img": resources.status.online_link,
                "shared_img": resources.status.shared,
                "locked_img": resources.status.locked,
            },
        ),
    )

    pwh.add(tv_pane_frame, minsize=40, width=250)
    pwh.add(file_manager.tv2, minsize=80, width=170)
    pwh.add(file_manager.tab2, minsize=247)
    pwh.add(details_frame, minsize=40)

    search_entry.grid(row=0, column=0, sticky="e", padx=(5, 0), pady=5)
    search_button.grid(row=0, column=1, padx=(0, 5), pady=5, sticky="e")
    pwv.grid(row=0, column=0, sticky="nsew")
    breadcrumb.grid(row=0, column=0, sticky="ew")
    find_frame.grid(row=0, column=1, sticky="ew")
    sep.grid(row=1, column=0, columnspan=2, sticky="ew")
    pwh.grid(row=2, column=0, columnspan=2, sticky="nsew")
    treeview_widget.grid(row=0, column=0, sticky="ew")
    tv.grid(row=1, column=0, sticky="nsew")
    scrollbv.grid(row=0, column=1, rowspan=2, sticky="nsew")
    scrollbh.grid(row=2, column=0, sticky="nsew")
    rscrollbv.grid(row=0, column=1, sticky="nsew")
    details.grid(row=0, column=0, sticky="nsew")
    value_label.grid(row=0, column=0, sticky="se")
    progress_bar.grid(row=0, column=1, padx=5, sticky="se")
    sl.grid(row=0, column=2, padx=(0, 1), sticky="ns")
    message.grid(row=0, column=3, sticky="nse")
    sr.grid(row=0, column=4, padx=(1, 2), sticky="nse")
    sg.grid(row=0, column=5, sticky="se")

    # ScrollableNotebook now exposes these controls directly; do not depend on
    # fragile Tk-generated widget path names.
    left_arrow = tv_frame.leftArrow
    right_arrow = tv_frame.rightArrow
    tab_notebook = tv_frame.notebookTab

    workspace = GUIWorkspace(
        root=root,
        style=style,
        default_font=default_font,
        font=font,
        sel_bg=sel_bg,
        bg=bg,
        bgf=bgf,
        fgf=fgf,
        menubar=menubar,
        outer_frame=outer_frame,
        main_frame=main_frame,
        bottom_frame=bottom_frame,
        selector_frame=selector_frame,
        file_usage_frame=file_usage_frame,
        od_info_btn=od_info_btn,
        od_btn=od_btn,
        email_btn=email_btn,
        t_meeting_btn=t_meeting_btn,
        event_btn=event_btn,
        chat_btn=chat_btn,
        notes_btn=notes_btn,
        sp_btn=sp_btn,
        separator=separator,
        pwv=pwv,
        tv_frame=tv_frame,
        tv_inner_frame=tv_inner_frame,
        info_frame=info_frame,
        pwh=pwh,
        tv_pane_frame=tv_pane_frame,
        treeview_widget=treeview_widget,
        tv=tv,
        breadcrumb=breadcrumb,
        find_frame=find_frame,
        search_entry=search_entry,
        search_button=search_button,
        entry_manager=entry_manager,
        sep=sep,
        scrollbv=scrollbv,
        scrollbh=scrollbh,
        value_label=value_label,
        progress_bar=progress_bar,
        message=message,
        details_frame=details_frame,
        details=details,
        result_frame=result_frame,
        tvr=tvr,
        rscrollbv=rscrollbv,
        info_notebook=info_notebook,
        info_frame_log=info_frame_log,
        popup_manager=popup_manager,
        file_manager=file_manager,
        notebook_manager=notebook_manager,
        left_arrow=left_arrow,
        right_arrow=right_arrow,
        tab_notebook=tab_notebook,
        handle=handle,
    )
    ctx.widgets = workspace
    return workspace
