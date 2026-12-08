"""Shared context access for GUI command mixins."""
from __future__ import annotations


class CommandContextMixin:
    """Resolve legacy command names through the explicit GUIContext.

    This keeps command methods readable while avoiding module-level widget
    globals.  New methods should prefer ``self.ctx.widgets`` / ``self.ctx.state``
    directly; aliases exist to make the migration behavior-preserving.
    """

    _WORKSPACE_ALIASES = {
        "root": "root",
        "style": "style",
        "breadcrumb": "breadcrumb",
        "btn": "search_button",
        "chat_btn": "chat_btn",
        "details": "details",
        "details_frame": "details_frame",
        "email_btn": "email_btn",
        "event_btn": "event_btn",
        "file_usage_frame": "file_usage_frame",
        "infoFrame": "info_frame_log",
        "infoNB": "info_notebook",
        "menubar": "menubar",
        "notes_btn": "notes_btn",
        "od_btn": "od_btn",
        "pwv": "pwv",
        "pwh": "pwh",
        "search_entry": "search_entry",
        "separator": "separator",
        "selector_frame": "selector_frame",
        "sp_btn": "sp_btn",
        "t_meeting_btn": "t_meeting_btn",
        "tb": "tab_notebook",
        "tv": "tv",
        "tvr": "tvr",
        "tv_frame": "tv_frame",
        "tv_inner_frame": "tv_inner_frame",
        "tv_pane_frame": "tv_pane_frame",
        "result_frame": "result_frame",
        "value_label": "value_label",
        "pb": "progress_bar",
        "message": "message",
        "main_frame": "main_frame",
        "la": "left_arrow",
        "ra": "right_arrow",
        "file_manager": "file_manager",
        "popup_manager": "popup_manager",
    }

    _MENU_ALIASES = {
        "file_menu": "file",
        "odsmenu": "onedrive",
        "odlmenu": "odl",
        "projmenu": "project",
    }

    _RESOURCE_ALIASES = {
        "root_drive_img": ("gui", "root_drive"),
        "del_img": ("gui", "deleted"),
        "tenant_sync_img": ("gui", "tenant_sync"),
        "vault_closed_img": ("gui", "vault_closed"),
        "vault_open_img": ("gui", "vault_open"),
        "od_folder_img": ("gui", "od_folder"),
        "od_p_folder_img": ("gui", "od_p_folder"),
        "reg_img": ("gui", "registry"),
        "trash_img": ("gui", "trash"),
        "info_img": ("gui", "info"),
        "error_img": ("gui", "error"),
        "file_img": ("files", "file"),
        "file_del_img": ("files", "file_deleted"),
        "not_sync_file_img": ("files", "not_sync_file"),
        "not_link_file_img": ("files", "not_link_file"),
        "dir_img": ("folders", "dir"),
        "link_img": ("folders", "link"),
        "not_link_img": ("folders", "not_link"),
        "sync_img": ("folders", "sync"),
        "not_sync_img": ("folders", "not_sync"),
        "unknown_img": ("folders", "unknown"),
        "folder_color": (None, "folder_color"),
        "message_images": (None, "message_images"),
        "result_images": (None, "result_images"),
    }

    _STATE_ALIASES = {
        "rbin": "recycle_bin_items",
        "user_logs": "user_logs",
        "s_image": "image_cache",
        "cur_sel": "current_selection",
        "stop": "stop_event",
        "delay": "delay",
        "file_items": "file_items",
        "folder_type": "folder_type",
        "dragging_sash": "dragging_sash",
    }

    def __getattr__(self, name):
        if name in self._WORKSPACE_ALIASES:
            return getattr(self.ctx.require_widgets(), self._WORKSPACE_ALIASES[name])
        if name in self._MENU_ALIASES:
            return getattr(self.ctx.menus, self._MENU_ALIASES[name])
        if name in self._RESOURCE_ALIASES:
            group, attr = self._RESOURCE_ALIASES[name]
            resource = self.ctx.require_resources()
            return getattr(resource if group is None else getattr(resource, group), attr)
        if name in self._STATE_ALIASES:
            return getattr(self.ctx.state, self._STATE_ALIASES[name])
        if name == "file_manager":
            return self.ctx.require_widgets().file_manager
        if name == "log_manager":
            return self.ctx.managers.logs
        if name == "project_manager":
            return self.ctx.managers.project
        if name == "application_path":
            return self.ctx.application_path
        if name == "error_log_path":
            return self.ctx.error_log_path
        if name == "menu_data":
            return self.ctx.menu_data
        if name == "log_capture_string":
            return self.ctx.log_capture_string
        if name == "fus":
            return self.ctx.services.fus
        if name == "od_thumbnails":
            return self.ctx.services.od_thumbnails
        raise AttributeError(name)

    @property
    def _gui_context(self):
        return self.ctx

    @property
    def bg(self):
        return self.ctx.runtime.bg

    @bg.setter
    def bg(self, value):
        self.ctx.runtime.bg = value

    @property
    def bgf(self):
        return self.ctx.runtime.bgf

    @bgf.setter
    def bgf(self, value):
        self.ctx.runtime.bgf = value

    @property
    def fgf(self):
        return self.ctx.runtime.fgf

    @fgf.setter
    def fgf(self, value):
        self.ctx.runtime.fgf = value

    @property
    def default_font(self):
        return self.ctx.runtime.default_font

    @default_font.setter
    def default_font(self, value):
        self.ctx.runtime.default_font = value

    @property
    def bind_id(self):
        return getattr(self.ctx.runtime, "message_bind_id", None)

    @bind_id.setter
    def bind_id(self, value):
        self.ctx.runtime.message_bind_id = value
        project = getattr(self.ctx.managers, "project", None)
        if project is not None:
            project.callbacks.bind_id = value

    @property
    def reghive(self):
        return self.ctx.state.registry_hive

    @reghive.setter
    def reghive(self, value):
        self.ctx.state.registry_hive = value

    @property
    def recbin(self):
        return self.ctx.state.recycle_bin

    @recbin.setter
    def recbin(self, value):
        self.ctx.state.recycle_bin = value

    @property
    def proj_name(self):
        return self.ctx.state.project_name

    @proj_name.setter
    def proj_name(self, value):
        self.ctx.state.project_name = value

    @property
    def cstruct_df(self):
        return self.ctx.state.cstruct_df

    @cstruct_df.setter
    def cstruct_df(self, value):
        self.ctx.state.cstruct_df = value

    @property
    def sync_message(self):
        return self.ctx.state.sync_message

    @sync_message.setter
    def sync_message(self, value):
        self.ctx.state.sync_message = value

    def _get_theme_manager(self):
        return self.ctx.managers.theme

    def _get_search_manager(self):
        return self.ctx.managers.search

    def _get_tree_manager(self):
        return self.ctx.managers.tree

    def _get_tree_builder(self):
        return self.ctx.managers.tree_builder

    def _get_font_manager(self):
        return self.ctx.managers.font

    def _get_ui_state_manager(self):
        return self.ctx.managers.ui_state

    def _get_event_manager(self):
        return self.ctx.managers.events
