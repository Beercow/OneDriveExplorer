"""Tree/removal/notebook commands."""
import tkinter as tk
from .base import CommandContextMixin

class TreeCommandsMixin(CommandContextMixin):
    def thread_del_folder(self, iid):
        self.message.unbind('<Double-Button-1>', self.bind_id)
        self.value_label['text'] = ''
        self.sync_message = self.SyncMessage(self.root)
        if self._gui_context is not None:
            self._gui_context.state.sync_message = self.sync_message
        return self.run_background(
            self.remove_one_drive_folder,
            iid,
            tag='df',
            on_complete=self._task_complete('df'),
        )

    def remove_one_drive_folder(self, iid):
        self.widgets_disable()
        self.search_entry.delete(0, 'end')
        self.search_entry.configure(state='disabled')
        self.search_entry.configure(cursor='arrow')
        self.btn.configure(state='disabled')
        self.clear_search()
        self.breadcrumb.clear()
        self.tv.grid_forget()
        self.file_manager.tv2.delete(*self.file_manager.tv2.get_children())
        self.file_manager.tv3.delete(*self.file_manager.tv3.get_children())
        self.details.config(state='normal')
        self.details.delete('1.0', tk.END)
        self.details.config(state='disable')
        self.delete_item_and_descendants(self.tv, iid)
        self.tv.delete(*self.tv.get_children(iid))
        self.tv.delete(iid)
        self.tv.grid(row=1, column=0, sticky='nsew')
        if len(self.tv.get_children()) == 0:
            self.odsmenu.entryconfig('Unload all files', state='disable')
            self.file_menu.entryconfig("Export 'OneDrive Folders'", state='disable')
            if len(self.tv_frame.tabs()) == 1:
                self.projmenu.entryconfig('Save', state='disable')
                self.root.unbind('<Alt-s>')
                self.projmenu.entryconfig('SaveAs', state='disable')
                self.projmenu.entryconfig('Unload', state='disable')
                self.proj_name = None
                if self._gui_context is not None:
                    self._gui_context.state.project_name = None
        self.widgets_normal()

    def insert_search_result(self, iid, image, text, values, tags):
        self.tvr.insert('', 'end', iid=iid, image=image, text=text, values=values, tags=tags)

    def notebook_tab_closed(self, widget, index):
        """Close a result tab without desynchronizing the paired notebooks."""
        try:
            tab_id = widget.tabs()[index]
            tab_frame = self.tv_frame.get_frame(tab_id)
        except (IndexError, ValueError, tk.TclError):
            return

        # Log tabs keep the exact backing-dictionary key on their content
        # frame.  Do not derive it from the display text or current index; both
        # are presentation details and can change independently.
        log_key = getattr(tab_frame, '_ode_log_key', None)
        if log_key is not None:
            self.user_logs.pop(log_key, None)
            try:
                self.file_manager.log_correlation.invalidate()
            except Exception:
                pass

        thumbnail_key = getattr(tab_frame, '_ode_search_key', None)
        if thumbnail_key is not None:
            self.ctx.state.thumbnail_dataframes.pop(thumbnail_key, None)

        self.tv_frame.close(tab_id)
        widget.event_generate('<<NotebookClosedTab>>')

        # Thumbnail tabs may remain after the final log tab is closed.  Menu
        # state and log-only auxiliary widgets therefore follow the log backing
        # registry, not the total notebook tab count.
        if not self.user_logs:
            try:
                self.infoFrame.unbind('<Configure>')
            except Exception:
                pass
            for item in self.infoFrame.winfo_children():
                if '.!notebook.!frame.' in str(item):
                    item.destroy()
            self.odlmenu.entryconfig('Unload all ODL logs', state='disable')

        if len(self.tv_frame.tabs()) == 1:
            if len(self.tv.get_children()) == 0:
                self.projmenu.entryconfig('Save', state='disable')
                self.root.unbind('<Alt-s>')
                self.projmenu.entryconfig('SaveAs', state='disable')
                self.projmenu.entryconfig('Unload', state='disable')
                self.proj_name = None
                if self._gui_context is not None:
                    self._gui_context.state.project_name = None

    def handle_logs_deleted(self):
        self.proj_name = None
        if self._gui_context is not None:
            self._gui_context.state.project_name = None
