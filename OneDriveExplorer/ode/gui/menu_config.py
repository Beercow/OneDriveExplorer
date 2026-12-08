"""Application managers and menu commands for the desktop GUI."""
from __future__ import annotations

import ctypes
from types import SimpleNamespace

from ode.controllers import (
    ImportCallbacks,
    ImportData,
    ImportManager,
    ImportWidgets,
    LogManager,
    LogWidgets,
    ProjectCallbacks,
    ProjectData,
    ProjectManager,
    ProjectWidgets,
)


def build_workflow_managers(ctx, callbacks):
    """Compose import/log/project managers after the menu shells exist."""
    w = ctx.require_widgets()
    m = ctx.menus

    import_widgets = ImportWidgets(
        root=w.root,
        message=w.message,
        progress_bar=w.progress_bar,
        value_label=w.value_label,
        tv_frame=w.tv_frame,
        file_usage_frame=w.file_usage_frame,
    )
    import_data = ImportData(
        fus=ctx.services.fus,
        od_thumbnails=ctx.services.od_thumbnails,
        image_cache=ctx.state.image_cache,
        thumbnail_dataframes=ctx.state.thumbnail_dataframes,
        application_path=ctx.application_path,
    )
    import_callbacks = ImportCallbacks(
        start_parsing=callbacks.start_parsing,
        widgets_disable=callbacks.widgets_disable,
        widgets_normal=callbacks.widgets_normal,
        unbind_message=lambda: w.message.unbind(
            "<Double-Button-1>",
            ctx.runtime.message_bind_id,
        ),
        progress=getattr(callbacks, "progress", None),
    )
    import_manager = ImportManager(import_widgets, import_data, import_callbacks)

    log_widgets = LogWidgets(
        root=w.root,
        tv=w.tv,
        tv_frame=w.tv_frame,
        info_frame=w.info_frame_log,
        search_entry=w.search_entry,
        breadcrumb=w.breadcrumb,
        file_manager=w.file_manager,
        progress_bar=w.progress_bar,
        value_label=w.value_label,
        message=w.message,
        odl_menu=m.odl,
        project_menu=m.project,
        busy_gif=ctx.application_path + "/Images/gui/load.gif",
    )
    log_manager = LogManager(
        widgets=log_widgets,
        user_logs=ctx.state.user_logs,
        menu_data=ctx.menu_data,
        widgets_disable=callbacks.widgets_disable,
        widgets_normal=callbacks.widgets_normal,
        save_project=lambda: ctx.managers.project.save(),
        log_capture_string=ctx.log_capture_string,
        on_logs_deleted=callbacks.handle_logs_deleted,
        run_background=callbacks.run_background,
        dispatcher=ctx.managers.dispatcher,
        progress_callback=getattr(callbacks, "progress", None),
    )

    project_widgets = ProjectWidgets(
        root=w.root,
        tv=w.tv,
        tv_frame=w.tv_frame,
        search_entry=w.search_entry,
        breadcrumb=w.breadcrumb,
        file_manager=w.file_manager,
        progress_bar=w.progress_bar,
        value_label=w.value_label,
        message=w.message,
        info_frame=w.info_frame_log,
        project_menu=m.project,
        odl_menu=m.odl,
        odsmenu=m.onedrive,
        file_menu=m.file,
    )
    project_callbacks = ProjectCallbacks(
        save_project=ctx.services.save_project,
        snapshot_project=ctx.services.snapshot_project,
        snapshot_project_steps=ctx.services.snapshot_project_steps,
        load_project=ctx.services.load_project,
        widgets_disable=callbacks.widgets_disable,
        widgets_normal=callbacks.widgets_normal,
        clear_search=callbacks.clear_search,
        clear_all=callbacks.clear_all,
        check_if_ready=callbacks.check_if_ready,
        sync_message=callbacks.sync_message,
        bind_id=ctx.runtime.message_bind_id,
        load_images=ctx.services.load_images,
        rebind=callbacks.rebind,
        log_manager=log_manager,
        run_background=callbacks.run_background,
        progress=ctx.managers.progress,
    )
    project_data = ProjectData(
        user_logs=ctx.state.user_logs,
        file_items=ctx.state.file_items,
        fus=ctx.services.fus,
        file_usage_frame=w.file_usage_frame,
        od_thumbnails=ctx.services.od_thumbnails,
        thumbnail_dataframes=ctx.state.thumbnail_dataframes,
        thumbnail_icon=ctx.application_path + "/Images/titles/OneDrive.ico",
        log_capture_string=ctx.log_capture_string,
        busy_gif=ctx.application_path + "/Images/gui/load.gif",
    )
    project_manager = ProjectManager(project_widgets, project_callbacks, project_data)

    ctx.managers.imports = import_manager
    ctx.managers.logs = log_manager
    ctx.managers.project = project_manager
    return SimpleNamespace(imports=import_manager, logs=log_manager, project=project_manager)


def configure_menus(ctx, callbacks):
    """Populate menu commands after all managers have been composed."""
    w = ctx.require_widgets()
    r = ctx.require_resources()
    m = ctx.menus
    import_manager = ctx.managers.imports
    log_manager = ctx.managers.logs
    project_manager = ctx.managers.project

    def select_theme(theme_name):
        try:
            current = w.style.theme_use()
            m.themes.entryconfig(m.themes.index(current), background="")
        except Exception:
            pass
        w.root.set_theme(theme_name)
        w.style.map(
            "Treeview",
            foreground=ctx.managers.theme.fixed_map("foreground"),
            background=ctx.managers.theme.fixed_map("background"),
        )
        m.themes.entryconfig(m.themes.index(w.style.theme_use()), background="grey")
        callbacks.save_settings()
        # Theme changes can emit <<ThemeChanged>> while the ttk theme is still
        # settling.  Queue one coalesced refresh instead of repainting every
        # custom pane immediately and then doing the same work again at idle.
        ctx.managers.theme.request_refresh()
        w.notebook_manager.configure()
        w.entry_manager.configure()

    for theme_name in sorted(w.root.get_themes()):
        m.themes.add_command(label=theme_name, command=lambda t=theme_name: select_theme(t))

    m.imports.add_command(
        label="Import JSON",
        image=r.menu.json,
        compound="left",
        command=import_manager.import_json,
    )
    m.imports.add_command(
        label="Import CSV",
        image=r.menu.csv,
        compound="left",
        command=import_manager.import_csv,
    )

    m.onedrive.add_command(
        label="Profile",
        image=r.menu.profile,
        compound="left",
        command=lambda: callbacks.open_profile(m.onedrive),
        accelerator="Ctrl+O",
    )
    m.onedrive.add_separator()
    m.onedrive.add_command(
        label="Load Individual Files",
        image=r.menu.load_individual,
        compound="left",
        command=import_manager.load_ind,
    )
    m.onedrive.add_cascade(
        label="Import Saved Data",
        image=r.menu.saved,
        compound="left",
        menu=m.imports,
    )
    m.onedrive.add_separator()
    m.onedrive.add_command(
        label="Unload all files",
        image=r.menu.unload_all,
        compound="left",
        command=callbacks.thread_clear_all,
        accelerator="Alt+0",
    )
    m.onedrive.entryconfig("Unload all files", state="disable")

    m.odl.add_command(
        label="Load ODL logs",
        image=r.menu.open_folder,
        compound="left",
        command=log_manager.open_folder,
    )
    m.odl.add_command(
        label="Import CSV",
        image=r.menu.csv,
        compound="left",
        command=log_manager.import_csv,
    )
    m.odl.add_command(
        label="Unload all ODL logs",
        image=r.menu.unload_all,
        compound="left",
        command=log_manager.delete_logs,
    )
    m.odl.entryconfig("Unload all ODL logs", state="disable")

    m.project.add_command(
        label="Load",
        image=r.menu.load_project,
        compound="left",
        accelerator="Alt+2",
        command=project_manager.load,
    )
    m.project.add_command(
        label="Save",
        image=r.menu.save,
        compound="left",
        accelerator="Alt+S",
        command=project_manager.save,
    )
    m.project.add_command(
        label="SaveAs",
        image=r.menu.save_as,
        compound="left",
        command=project_manager.save_as,
    )
    m.project.add_command(
        label="Unload",
        image=r.menu.unload_project,
        compound="left",
        command=lambda: [callbacks.thread_clear_all(), log_manager.delete_logs()],
    )
    m.project.entryconfig("Save", state="disable")
    w.root.unbind("<Alt-s>")
    m.project.entryconfig("SaveAs", state="disable")
    m.project.entryconfig("Unload", state="disable")

    m.export.add_command(
        label="PNG",
        image=r.menu.png,
        compound="left",
        command=lambda: callbacks.export_tree(ext="PNG"),
    )
    m.export.add_command(
        label="PDF",
        image=r.menu.pdf,
        compound="left",
        command=lambda: callbacks.export_tree(ext="PDF"),
    )

    m.file.add_command(
        label="Live system",
        image=r.menu.live,
        compound="left",
        command=lambda: [
            w.message.unbind("<Double-Button-1>", ctx.runtime.message_bind_id),
            callbacks.run_background(callbacks.live_system, m.file),
        ],
    )
    m.file.add_cascade(
        label="OneDrive metadata", menu=m.onedrive, image=r.menu.ods, compound="left"
    )
    m.file.add_cascade(
        label="OneDrive logs", menu=m.odl, image=r.folders.directory, compound="left"
    )
    m.file.entryconfig("OneDrive logs", state="normal" if ctx.menu_data["odl"] else "disable")
    m.file.add_separator()
    m.file.add_cascade(label="Project", menu=m.project, image=r.menu.project, compound="left")
    m.file.add_separator()
    m.file.add_cascade(
        label="Export 'OneDrive Folders'",
        menu=m.export,
        image=r.menu.save_as,
        compound="left",
    )
    m.file.add_separator()
    m.file.add_command(label="Exit", image=r.menu.exit, compound="left", command=callbacks.quit)
    m.file.entryconfig("Export 'OneDrive Folders'", state="disable")

    m.options.add_command(
        label="Font",
        image=r.menu.font,
        compound="left",
        command=lambda: w.root.tk.call("tk", "fontchooser", "show"),
    )
    m.options.add_cascade(label="Skins", image=r.menu.skin, compound="left", menu=m.themes)
    m.options.add_separator()
    m.options.add_command(
        label="Sync with Github",
        image=r.menu.github_sync,
        compound="left",
        command=lambda: [callbacks.sync(), callbacks.sync_message(w.root)],
    )
    m.options.add_separator()
    m.options.add_command(
        label="Preferences",
        image=r.menu.preferences,
        compound="left",
        command=callbacks.show_preferences,
    )

    m.view.add_command(
        label="Messages",
        image=r.menu.messages,
        accelerator="Ctrl+M",
        compound="left",
        command=callbacks.show_messages,
    )
    m.view.add_separator()
    m.view.add_command(
        label="CStructs",
        image=r.menu.cstructs,
        compound="left",
        command=callbacks.show_cstructs,
    )
    m.view.entryconfig("CStructs", state="disabled")

    m.help.add_command(
        label="Quick help", image=r.menu.help, compound="left", command=callbacks.show_help
    )
    m.help.add_command(
        label="About", image=r.menu.ode_small, compound="left", command=callbacks.show_about
    )

    w.menubar.add_cascade(label="File", menu=m.file)
    w.menubar.add_cascade(label="Options", menu=m.options)
    w.menubar.add_cascade(label="View", menu=m.view)
    w.menubar.add_cascade(label="Help", menu=m.help)
    m.themes.entryconfig(m.themes.index(w.style.theme_use()), background="grey")

    try:
        if not ctypes.windll.shell32.IsUserAnAdmin():
            m.file.entryconfig("Live system", state="disabled")
    except Exception:
        # Non-Windows import/architecture checks should not fail here.
        m.file.entryconfig("Live system", state="disabled")
