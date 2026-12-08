"""Composition of GUI controllers/managers from an explicit GUI context."""
from __future__ import annotations

from ode.controllers import (
    EventManager,
    FontManager,
    SearchManager,
    ThemeManager,
    TreeBuilder,
    TreeManager,
    UIStateManager,
)
from ode.views.tree import CreateImage, Result


def build_core_managers(ctx, callbacks):
    """Build controllers that depend only on workspace/resources/menu shells."""
    w = ctx.require_widgets()
    r = ctx.require_resources()
    m = ctx.menus

    theme = ThemeManager({
        "style": lambda: w.style,
        "pwv": lambda: w.pwv,
        "pwh": lambda: w.pwh,
        "details": lambda: w.details,
        "details_frame": lambda: w.details_frame,
        "file_usage_frame": lambda: w.file_usage_frame,
        "separator": lambda: w.separator,
        "tv_pane_frame": lambda: w.tv_pane_frame,
        "breadcrumb": lambda: w.breadcrumb,
        "message": lambda: w.message,
        "selector_frame": lambda: w.selector_frame,
        "value_label": lambda: w.value_label,
        "la": lambda: w.left_arrow,
        "ra": lambda: w.right_arrow,
        "root": lambda: w.root,
        "set_theme_colors": lambda: callbacks.set_theme_colors,
    })

    search = SearchManager({
        "root": lambda: w.root,
        "search_entry": lambda: w.search_entry,
        "btn": lambda: w.search_button,
        "breadcrumb": lambda: w.breadcrumb,
        "tv": lambda: w.tv,
        "file_manager": lambda: w.file_manager,
        "Result": lambda: Result,
        "result_images": lambda: r.result_images,
        "s_image": lambda: ctx.state.image_cache,
        "file_items": lambda: ctx.state.file_items,
        "insert_search_result": lambda: callbacks.insert_search_result,
        "rebind": lambda: callbacks.rebind,
        "pwh": lambda: w.pwh,
        "result_frame": lambda: w.result_frame,
        "tv_pane_frame": lambda: w.tv_pane_frame,
        "details": lambda: w.details,
        "details_frame": lambda: w.details_frame,
        "tvr": lambda: w.tvr,
        "file_usage_frame": lambda: w.file_usage_frame,
        "thumbnail_sources": lambda: ctx.state.thumbnail_dataframes,
        "ui_state": lambda: ctx.managers.ui_state,
        "file_usage_buttons": lambda: {
            "email": w.email_btn,
            "meeting": w.t_meeting_btn,
            "event": w.event_btn,
            "chat": w.chat_btn,
            "notes": w.notes_btn,
            "sharepoint": w.sp_btn,
        },
        "od_btn": lambda: w.od_btn,
        "tv_frame": lambda: w.tv_frame,
    })

    tree = TreeManager({
        "root": lambda: w.root,
        "tv": lambda: w.tv,
        "file_items": lambda: ctx.state.file_items,
        "value_label": lambda: w.value_label,
        "widgets_disable": lambda: callbacks.widgets_disable,
        "clear_search": lambda: callbacks.clear_search,
        "breadcrumb": lambda: w.breadcrumb,
        "file_manager": lambda: w.file_manager,
        "details": lambda: w.details,
        "odsmenu": lambda: m.onedrive,
        "file_menu": lambda: m.file,
        "search_entry": lambda: w.search_entry,
        "btn": lambda: w.search_button,
        "details_frame": lambda: w.details_frame,
        "tv_frame": lambda: w.tv_frame,
        "projmenu": lambda: m.project,
        "set_proj_name": lambda: callbacks.set_project_name,
    })

    tree_builder = TreeBuilder({
        "tv": lambda: w.tv,
        "root_drive_img": lambda: r.gui.root_drive,
        "del_img": lambda: r.gui.deleted,
        "file_del_img": lambda: r.files.file_deleted,
        "file_items": lambda: ctx.state.file_items,
        "tenant_sync_img": lambda: r.gui.tenant_sync,
        "od_p_folder_img": lambda: r.gui.od_p_folder,
        "od_folder_img": lambda: r.gui.od_folder,
        "not_sync_file_img": lambda: r.files.not_sync_file,
        "not_link_file_img": lambda: r.files.not_link_file,
        "file_img": lambda: r.files.file,
        "folder_type": lambda: ctx.state.folder_type,
        "folder_color": lambda: r.folder_color,
        "dir_img": lambda: r.folders.dir,
        "sync_img": lambda: r.folders.sync,
        "not_sync_img": lambda: r.folders.not_sync,
        "not_link_img": lambda: r.folders.not_link,
        "unknown_img": lambda: r.folders.unknown,
        "CreateImage": lambda: CreateImage,
        "s_image": lambda: ctx.state.image_cache,
        "vault_closed_img": lambda: r.gui.vault_closed,
        "link_img": lambda: r.folders.link,
        "vault_open_img": lambda: r.gui.vault_open,
        "fus": lambda: ctx.services.fus,
        "file_usage_frame": lambda: w.file_usage_frame,
        "progress": lambda: ctx.managers.progress,
    })

    font = FontManager({
        "root": lambda: w.root,
        "details": lambda: w.details,
        "infoFrame": lambda: w.info_frame_log,
        "style": lambda: w.style,
        "menu_data": lambda: ctx.menu_data,
        "details_frame": lambda: w.details_frame,
        "default_font": lambda: ctx.runtime.default_font,
        "set_default_font": lambda: callbacks.set_default_font,
        "save_settings": lambda: callbacks.save_settings,
    })

    ui_state = UIStateManager({
        "bind_events": lambda: callbacks.bind_events,
        "btn": lambda: w.search_button,
        "chat_btn": lambda: w.chat_btn,
        "details": lambda: w.details,
        "details_frame": lambda: w.details_frame,
        "email_btn": lambda: w.email_btn,
        "event_btn": lambda: w.event_btn,
        "file_usage_frame": lambda: w.file_usage_frame,
        "infoFrame": lambda: w.info_frame_log,
        "infoNB": lambda: w.info_notebook,
        "menubar": lambda: w.menubar,
        "notes_btn": lambda: w.notes_btn,
        "od_btn": lambda: w.od_btn,
        "on_enter": lambda: callbacks.on_enter,
        "on_leave": lambda: callbacks.on_leave,
        "pwv": lambda: w.pwv,
        "rebind": lambda: callbacks.rebind,
        "search_entry": lambda: w.search_entry,
        "has_searchable_data": lambda: (
            bool(w.tv.get_children())
            or bool(getattr(w.file_usage_frame, "profiles", {}))
            or bool(ctx.state.thumbnail_dataframes)
        ),
        "separator": lambda: w.separator,
        "sp_btn": lambda: w.sp_btn,
        "t_meeting_btn": lambda: w.t_meeting_btn,
        "tb": lambda: w.tab_notebook,
        "tv": lambda: w.tv,
        "tv_frame": lambda: w.tv_frame,
        "unbind_events": lambda: callbacks.unbind_events,
    })

    events = EventManager({
        "style": lambda: w.style,
        "change_color": lambda: callbacks.change_color,
        "bgf": lambda: ctx.runtime.bgf,
    })

    managers = ctx.managers
    managers.theme = theme
    managers.search = search
    managers.tree = tree
    managers.tree_builder = tree_builder
    managers.font = font
    managers.ui_state = ui_state
    managers.events = events
    managers.popup = w.popup_manager
    managers.file = w.file_manager
    managers.notebook = w.notebook_manager
    return managers
