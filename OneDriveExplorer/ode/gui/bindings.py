"""Keyboard/mouse/event bindings for the desktop GUI."""
from __future__ import annotations

import keyboard

from ode.views.components import ToolTipManager


def bind_workspace_events(ctx, callbacks):
    w = ctx.require_widgets()

    tooltips = ToolTipManager(w.search_entry)
    ctx.managers.tooltips = tooltips

    w.tv.bind("<<TreeviewSelect>>", w.file_manager.new_selection)
    w.tv.bind("<Button-1>", lambda event=None: callbacks.clear_search())
    w.tv.bind("<Button-3>", w.popup_manager.do_popup)
    w.tvr.bind("<<TreeviewSelect>>", callbacks.search_result_selected)
    w.tvr.bind("<Double-Button-1>", callbacks.open_search_result)
    w.tv.bind("<Alt-Down>", lambda event=None: w.popup_manager.open_children(w.tv.selection()))
    w.tv.bind("<Alt-Up>", lambda event=None: w.popup_manager.close_children(w.tv.selection()))

    w.root.bind("<Control-o>", lambda event=None: callbacks.open_profile(ctx.menus.file))
    w.root.bind("<Control-m>", lambda event=None: callbacks.show_messages())
    w.root.bind("<Alt-KeyPress-0>", lambda event=None: callbacks.clear_all())
    w.root.bind("<<NotebookTabChanged>>", lambda event=None: callbacks.log_tab())
    def submit_search(event=None):
        callbacks.thread_search()
        callbacks.sync_message(w.root)
        return "break"

    w.search_entry.bind("<Return>", submit_search)
    w.search_entry.bind("<KP_Enter>", submit_search)
    w.search_entry.bind("<KeyRelease>", callbacks.click)
    bind_id = w.message.bind("<Double-Button-1>", lambda event=None: callbacks.show_messages())

    # Notebook tab tooltips.  Details/Metadata tabs live in the nested
    # DetailsFrame notebook and must be bound explicitly.
    tooltips.bind_notebook(w.details_frame.notebook)
    tooltips.bind_notebook(w.info_notebook)
    tooltips.bind_notebook(w.tab_notebook)
    w.search_entry.bind("<Motion>", tooltips.motion, add="+")

    # Preserve the existing keyboard module initialization behavior.
    keyboard.is_pressed("shift")

    tooltips.create_tooltip(
        w.message,
        text=(
            "Total messages\n"
            "  Contains the total number of messages available. A yellow\n"
            "  background indicates a warning message is available. A red\n"
            "  background indicates an error message is available."
        ),
        flip=True,
    )

    ctx.runtime.message_bind_id = bind_id
    return bind_id


def bind_project_shortcuts(ctx):
    w = ctx.require_widgets()
    project = ctx.managers.project
    w.root.bind("<Alt-KeyPress-2>", lambda event=None: project.load())
    w.root.bind("<Alt-s>", lambda event=None: project.save())
