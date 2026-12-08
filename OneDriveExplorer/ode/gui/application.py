"""OneDriveExplorer desktop application composition root."""
from __future__ import annotations

import argparse
import logging
import threading
from functools import partial
from types import SimpleNamespace

from ode.app_meta import VERSION
from ode.parsers import fileusagesync, load_cparser, thumbnails
from ode.renderers.project import (
    load_images, load_project, save_project, snapshot_project, snapshot_project_steps,
)
from ode.views import About, CStructs, Help, Messages, Preferences, QuitDialog
from ode.views.dialogs import SyncMessage as _SyncMessage

from .bindings import bind_project_shortcuts, bind_workspace_events
from .bootstrap import bootstrap_gui
from .commands import CoreCommandsMixin, ParsingCommandsMixin, TreeCommandsMixin, UICommandsMixin
from .context import GUIContext, GUIState
from .managers import build_core_managers
from .menu_config import build_workflow_managers, configure_menus
from .menus import create_menu_shells
from .progress import GUIProgressController
from .resources import load_resources
from .tasks import TkDispatcher, TkTaskRunner
from .workspace import WorkspaceCallbacks, build_workspace, create_root


class GUIApplication(
    ParsingCommandsMixin,
    UICommandsMixin,
    TreeCommandsMixin,
    CoreCommandsMixin,
):
    """Compose and run the desktop application.

    The class is intentionally a composition root: parsers stay in ``ode.services``,
    widgets stay in ``ode.views`` / ``ode.gui.workspace``, and controllers stay in
    ``ode.controllers``.  Command mixins only adapt user actions to those layers.
    """

    def __init__(self):
        self.ctx: GUIContext | None = None
        self.args = None
        self.SyncMessage = None
        self._gui_workflow = None
        self._gui_parsing_service = None
        self._gui_profile_service = None
        self._gui_export_service = None
        self._gui_parse_started = 0.0
        self.bootstrap = None

    def _parse_args(self):
        parser = argparse.ArgumentParser()
        parser.add_argument(
            "--cstructs",
            help=(
                "The path where ODL cstructs are located. Defaults to 'cstructs' "
                "folder where program was executed."
            ),
        )
        return parser.parse_args()

    def _compose_context(self):
        bootstrap = bootstrap_gui()
        self.bootstrap = bootstrap
        self.args = self._parse_args()

        ctx = GUIContext(
            application_path=bootstrap.application_path,
            error_log_path=bootstrap.error_log_path,
            menu_data=bootstrap.menu_data,
            log_capture_string=bootstrap.log_capture_string,
            state=GUIState(),
        )
        ctx.runtime.version = VERSION
        ctx.services.fus = fileusagesync.SQLiteTableExporter()
        ctx.services.od_thumbnails = thumbnails.SQLiteTableExporter()
        ctx.services.save_project = save_project
        ctx.services.snapshot_project = snapshot_project
        ctx.services.snapshot_project_steps = snapshot_project_steps
        ctx.services.load_project = load_project
        ctx.services.load_images = load_images
        self.ctx = ctx

        self.SyncMessage = partial(
            _SyncMessage,
            application_path=ctx.application_path,
            style_provider=lambda: self.style,
            get_parent=bootstrap.winapi.get_parent,
            get_window_long=bootstrap.winapi.get_window_long,
            set_window_long=bootstrap.winapi.set_window_long,
            gwl_style=bootstrap.winapi.gwl_style,
            ws_maximizebox=bootstrap.winapi.ws_maximizebox,
            ws_minimizebox=bootstrap.winapi.ws_minimizebox,
        )
        return ctx

    def _compose_workspace(self):
        ctx = self.ctx
        callbacks = WorkspaceCallbacks(
            clear_search=self.clear_search,
            thread_search=self.thread_search,
            sync_message=self.SyncMessage,
            thread_del_folder=self.thread_del_folder,
            notebook_tab_closed=self.notebook_tab_closed,
            font_changed=self.font_changed,
        )
        root = create_root(ctx, callbacks)
        root.report_callback_exception = self.report_callback_exception
        threading.excepthook = self.thread_exception_handler

        ctx.resources = load_resources(ctx.application_path)
        workspace = build_workspace(ctx, ctx.resources, callbacks)
        ctx.menus = create_menu_shells(workspace)
        return workspace

    def _compose_controllers(self):
        ctx = self.ctx
        core_callbacks = SimpleNamespace(
            set_theme_colors=self._set_theme_colors,
            insert_search_result=self.insert_search_result,
            rebind=self.rebind,
            widgets_disable=self.widgets_disable,
            widgets_normal=self.widgets_normal,
            clear_search=self.clear_search,
            clear_all=self.clear_all,
            set_project_name=self._set_tree_manager_proj_name,
            set_default_font=self._set_default_font,
            save_settings=self.save_settings,
            bind_events=self.bind_events,
            unbind_events=self.unbind_events,
            on_enter=self.on_enter,
            on_leave=self.on_leave,
            change_color=self.change_color,
        )
        build_core_managers(ctx, core_callbacks)
        ctx.managers.dispatcher = TkDispatcher(self.root)
        ctx.managers.progress = GUIProgressController(
            self.root,
            self.pb,
            self.value_label,
            dispatcher=ctx.managers.dispatcher,
        )
        ctx.managers.tasks = TkTaskRunner(self.root)

        binding_callbacks = SimpleNamespace(
            clear_search=self.clear_search,
            clear_all=self.clear_all,
            open_profile=self.open_profile,
            show_messages=self.show_messages,
            thread_search=self.thread_search,
            sync_message=self.SyncMessage,
            click=self.click,
            log_tab=self.log_tab,
            search_result_selected=self.search_result_selected,
            open_search_result=self.open_search_result,
        )
        bind_workspace_events(ctx, binding_callbacks)

        workflow_callbacks = SimpleNamespace(
            start_parsing=self.start_parsing,
            widgets_disable=self.widgets_disable,
            widgets_normal=self.widgets_normal,
            handle_logs_deleted=self.handle_logs_deleted,
            clear_search=self.clear_search,
            clear_all=self.clear_all,
            check_if_ready=self.check_if_ready,
            sync_message=self.SyncMessage,
            rebind=self.rebind,
            run_background=self.run_background,
            progress=self._gui_progress,
        )
        build_workflow_managers(ctx, workflow_callbacks)

        menu_callbacks = SimpleNamespace(
            open_profile=self.open_profile,
            thread_clear_all=self.thread_clear_all,
            export_tree=self.export_tree,
            live_system=self.live_system,
            run_background=self.run_background,
            quit=self.quit,
            sync=self.sync,
            sync_message=self.SyncMessage,
            save_settings=self.save_settings,
            show_preferences=self.show_preferences,
            show_messages=self.show_messages,
            show_cstructs=self.show_cstructs,
            show_help=self.show_help,
            show_about=self.show_about,
        )
        configure_menus(ctx, menu_callbacks)
        bind_project_shortcuts(ctx)

    def show_messages(self):
        return Messages(
            self.root,
            self.application_path,
            self.log_capture_string,
            self.message,
            self.message_images,
            self.info_img,
            self.error_img,
        )

    def show_preferences(self):
        return Preferences(
            self.root,
            self.menu_data,
            self.application_path,
            self.file_menu,
            self.infoFrame,
        )

    def show_cstructs(self):
        # The menu is disabled while the startup/reload task is running, but
        # keep this guard for programmatic calls and queued menu events.
        if self.ctx.state.cstruct_loading or not self.ctx.state.cstruct_ready:
            return None
        return CStructs(self.root, self.cstruct_df, self.application_path)

    def _set_cstruct_loading_ui(self, loading: bool) -> None:
        """Gate parser-dependent commands while CStructs load in the background."""
        self.ctx.state.cstruct_loading = bool(loading)
        if loading:
            self.ctx.state.cstruct_ready = False

        # Loading mutates the process-wide ODL CStruct parser/cache, so do not
        # allow parsing, project loading, or GitHub sync to race it.  Keep the
        # window, Messages, and Help responsive while the task runs.
        try:
            self.menubar.entryconfig("File", state="disabled" if loading else "normal")
            self.menubar.entryconfig("Options", state="disabled" if loading else "normal")
        except Exception:
            pass
        try:
            self.ctx.menus.view.entryconfig(
                "CStructs", state="disabled" if loading else "normal"
            )
        except Exception:
            pass

    def _start_cstruct_load(self, force: bool = False) -> None:
        """Load/compile ODL CStructs without blocking Tk's event loop."""
        if self.ctx.state.cstruct_loading:
            return

        self._set_cstruct_loading_ui(True)
        progress = getattr(self.ctx.managers, "progress", None)
        if progress is not None:
            progress.status(
                "Reloading ODL CStructs..." if force else "Loading ODL CStructs..."
            )

        outcome = {}

        def work():
            try:
                outcome["df"] = load_cparser(self.args.cstructs, force=force)
            except BaseException as exc:
                # Re-raise on Tk's thread in the completion callback so the
                # application's normal Tk exception handler writes the error
                # log and presents it safely.
                outcome["error"] = exc
                outcome["traceback"] = exc.__traceback__

        def complete(_handle):
            self.ctx.state.cstruct_loading = False
            if "error" in outcome:
                self._set_cstruct_loading_ui(False)
                if progress is not None:
                    progress.reset("Unable to load ODL CStructs")
                raise outcome["error"].with_traceback(outcome["traceback"])

            self.cstruct_df = outcome.get("df")
            self.ctx.state.cstruct_df = self.cstruct_df
            self.ctx.state.cstruct_ready = True
            self._set_cstruct_loading_ui(False)

            try:
                count = int(getattr(self.cstruct_df, "shape", (0,))[0])
            except Exception:
                count = 0
            if progress is not None:
                progress.reset(f"CStructs loaded: {count}")
            self._update_startup_message()
            logging.info(
                "OneDriveExplorer %s ready; %d ODL CStruct(s) loaded.",
                VERSION,
                count,
            )

        self.ctx.managers.tasks.run(
            work,
            on_complete=complete,
            tag="cstruct_startup" if not force else "cstruct_reload",
        )

    def show_help(self):
        return Help(self.root, self.application_path, self.style)

    def show_about(self):
        return About(
            self.root,
            self.application_path,
            self.ctx.resources.gui.ode,
            VERSION,
        )

    def quit(self):
        return QuitDialog(self.root, self.application_path, self.sync_message)

    def _update_startup_message(self):
        count = len(self.log_capture_string.getvalue().split("\n")) - 1
        self.message["text"] = f"{count}"
        log_text = self.log_capture_string.getvalue()
        if "INFO," in log_text:
            self.message["background"] = ""
            self.message["foreground"] = ""
        if "WARNING," in log_text:
            self.message["background"] = "yellow"
            self.message["foreground"] = "black"
        if "ERROR," in log_text:
            self.message["background"] = "red"
            self.message["foreground"] = ""

    def run(self):
        self._compose_context()
        self._compose_workspace()
        self._compose_controllers()

        logging.info("OneDriveExplorer %s GUI initialized.", VERSION)
        self._update_startup_message()

        # Do not hold Tk startup behind YAML validation/CStruct compilation.
        # Close the splash, enter the event loop, then start the parser build
        # from an idle callback so the first window frame is paintable first.
        if self.bootstrap.splash is not None:
            self.bootstrap.splash.close()

        self.switch_view(self.od_btn, True)
        self.root.after_idle(self._start_cstruct_load)
        self.root.mainloop()


def main():
    GUIApplication().run()
