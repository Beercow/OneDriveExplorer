"""FileManager coordinator and dependency assembly for OneDriveExplorer."""

import threading

from .navigation import FileNavigation
from .events import TreeviewEvents
from .configuration import TreeviewConfiguration
from .log_correlation import LogCorrelation
from .selection import FileSelection
from .widgets import FileManagerWidgets


def build_file_manager_dependencies(
    configuration,
    breadcrumb,
    treeview_components,
    ui_components,
    services,
    navigation_images,
):
    """Assemble FileManager dependencies without relying on module globals."""
    return {
        "style": configuration["style"],
        "breadcrumb": breadcrumb,
        "treeview": {
            "popup_manager": treeview_components["popup_manager"],
            "file_items": treeview_components["file_items"],
            "panes": treeview_components["panes"],
            "clear_search": treeview_components["clear_search"],
        },
        "log": {
            "root": ui_components["root"],
            "info_frame": ui_components["info_frame"],
            "info_notebook": ui_components["info_notebook"],
            "stop_event": services["stop_event"],
            "table_class": services["table_class"],
            "log_panel_class": services.get("log_panel_class"),
            "user_logs": services.get("user_logs"),
        },
        "selection": {
            "menu_data": configuration["menu_data"],
            "details": ui_components["details"],
            "details_frame": ui_components["details_frame"],
        },
        "navigation": {
            "images": navigation_images,
            "image_cache": services["image_cache"],
            "file_items": treeview_components["file_items"],
            "create_image": services["create_image"],
        },
    }


class FileManager:
    def __init__(
        self, tv, parent, cur_sel, handle,
        columns=('Date_created', 'Date_accessed', 'Date_modified', 'Size'),
        *, dependencies,
    ):
        self.tv = tv
        self.bgf = dependencies["style"].lookup('Treeview', 'background')
        self.parent = parent
        self.columns = columns
        self.cur_sel = cur_sel
        self.handle = handle
        self.breadcrumb_list = dependencies["breadcrumb"]
        self.stop = threading.Event()
        self.status = []
        self.file = False

        self._dependencies = dependencies

        self._initialize_components(parent, columns)
        self._configure_components()

    def _initialize_components(self, parent, columns):
        """Construct file-pane widgets and cooperating view components."""
        self.widgets = FileManagerWidgets(self, parent, columns, self._dependencies["selection"]["menu_data"])
        self.widgets.initialize()

        self.treeview_events = TreeviewEvents(
            manager=self,
            **self._dependencies["treeview"],
        )

        self.treeview_configuration = TreeviewConfiguration(self, self._dependencies["selection"]["menu_data"])
        self.log_correlation = LogCorrelation(
            manager=self,
            tree=self.tv,
            **self._dependencies["log"],
        )

        self.file_selection = FileSelection(
            manager=self,
            **self._dependencies["selection"],
        )

    def _configure_components(self):
        """Configure widgets and event bindings in their original order."""
        self.configure_treeview()
        self.configure_columns()
        self.configure_tags()
        self.configure_bindings()

    def configure_treeview(self):
        return self.treeview_configuration.configure_treeview()
    def configure_tags(self):
        return self.treeview_configuration.configure_tags()
    def configure_bindings(self):
        return self.treeview_events.configure_bindings()

    def configure_columns(self):
        return self.treeview_configuration.configure_columns()
    def on_click(self, event):
        return self.treeview_events.on_click(event)

    def sort_treeviews_mixed(self, tree1, tree2, col, descending):
        return self.treeview_events.sort_treeviews_mixed(tree1, tree2, col, descending)

    def extract_number(self, s):
        return self.treeview_events.extract_number(s)

    def handle_click(self, event):
        return self.treeview_events.handle_click(event)

    def handle_double_click(self, event):
        return self.treeview_events.handle_double_click(event)

    def multiple_yview(self, *args):
        return self.treeview_events.multiple_yview(*args)

    def multiple_yview_scroll(self, event):
        return self.treeview_events.multiple_yview_scroll(event)

    def multiple_select(self, event):
        return self.treeview_events.multiple_select(event)

    def new_selection(self, event):
        return self.file_selection.new_selection(event)

    def select_item(self, event):
        return self.file_selection.select_item(event)

    def get_info(self, event):
        return self.log_correlation.get_info(event)

    def file_pane(self):
        navigation = FileNavigation(**self._dependencies["navigation"])
        return navigation.file_pane(self)

    def navigate_to_item(self, item_id):
        navigation = FileNavigation(**self._dependencies["navigation"])
        return navigation.navigate_to_item(self, item_id)
