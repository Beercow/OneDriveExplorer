"""General UI commands, font/theme helpers, and background task adapters."""
import os
import sys
from PIL import ImageGrab
from tkinter import filedialog
from ode.views import Messages
from .base import CommandContextMixin

class UICommandsMixin(CommandContextMixin):
    def rebind(self):
        self.bind_id = self.message.bind('<Double-Button-1>', lambda event=None: Messages(self.root, self.application_path, self.log_capture_string, self.message, self.message_images, self.info_img, self.error_img))
        if self._gui_context is not None:
            self._gui_context.runtime.message_bind_id = self.bind_id
            project = getattr(self._gui_context.managers, 'project', None)
            if project is not None:
                project.callbacks.bind_id = self.bind_id

    def log_tab(self):
        return self._get_ui_state_manager().sync_onedrive_info_pane()

    def export_tree(self, ext=None):
        filelocation = filedialog.asksaveasfilename(defaultextension=f'.{ext.lower()}')
        if filelocation:
            x = self.root.winfo_rootx() + self.main_frame.winfo_x() + self.tv_frame.winfo_x() + self.tv_inner_frame.winfo_x() + self.tv.winfo_x()
            y = self.root.winfo_rooty() + self.main_frame.winfo_y() + self.tv_frame.winfo_y() + self.tv_inner_frame.winfo_y() + self.tv.winfo_y()
            x1 = x + self.tv.winfo_width()
            y1 = y + self.tv.winfo_height()
            ImageGrab.grab().crop((x, y, x1, y1)).save(filelocation, ext, resolution=100.0)

    def _set_default_font(self, value):
        self.default_font = value
        if self._gui_context is not None:
            self._gui_context.runtime.default_font = value

    def split_font(self, font):
        return self._get_font_manager().split_font(font)

    def font_changed(self, font):
        return self._get_font_manager().font_changed(font)

    def apply_font_to_all(self, widget, font_obj):
        return self._get_font_manager().apply_font_to_all(widget, font_obj)

    def click(self, event):
        if len(self.search_entry.get()) > 0:
            self.search_entry.state(['!invalid'])
        else:
            self.search_entry.state(['invalid'])
            self.clear_search()

    def run_background(self, work, *args, on_complete=None, tag=None, **kwargs):
        return self.ctx.managers.tasks.run(
            work, *args, on_complete=on_complete, tag=tag, **kwargs
        )

    def _task_complete(self, tag):
        def complete(handle):
            self.check_if_ready(handle.thread, tag)
        return complete

    def sync(self):
        if getattr(sys, 'frozen', False):
            command = 'OneDriveExplorer.exe --sync --gui'
        else:
            command = 'start /wait cmd /c OneDriveExplorer.py --sync --gui'
        self.run_background(
            os.system,
            command,
            tag='s',
            on_complete=self._task_complete('s'),
        )

    def check_if_ready(self, thread, t_string):
        if thread.is_alive():
            self.root.after(200, self.check_if_ready, thread, t_string)
        else:
            if t_string == 'ts':
                self.widgets_normal()
                self.search_result()
            if t_string == 's':
                # GitHub sync may have changed the definitions.  Rebuild the
                # shared parser in the background just like startup so the GUI
                # remains responsive during YAML validation/compilation.
                self._start_cstruct_load(force=True)
            if t_string == 'tca' or t_string == 'df':
                self.sync_message = None
                if self._gui_context is not None:
                    self._gui_context.state.sync_message = None
                self.widgets_normal()
            if t_string == 'lp':
                self.root.event_generate('<Configure>')
                return

    def thread_search(self):
        self.clear_search()
        self.widgets_disable()
        self.message.unbind('<Double-Button-1>', self.bind_id)
        return self.run_background(
            self.search,
            tag='ts',
            on_complete=self._task_complete('ts'),
        )

    def thread_clear_all(self):
        self.message.unbind('<Double-Button-1>', self.bind_id)
        self.sync_message = self.SyncMessage(self.root)
        return self.run_background(
            self.clear_all,
            tag='tca',
            on_complete=self._task_complete('tca'),
        )

    def widgets_disable(self):
        return self._get_ui_state_manager().widgets_disable()

    def widgets_normal(self):
        return self._get_ui_state_manager().widgets_normal()

    def get_total_column_width(self):
        total_width = self.file_manager.tv3.column('#0', width=None)
        total_width += self.file_manager.tv2.column('#0', width=None)
        for col in self.file_manager.tv3['columns']:
            if self.menu_data[str(col)]:
                total_width += self.file_manager.tv3.column(col, width=None)
        return total_width

    def restrict_sash(self, *args):
        if self.dragging_sash:
            sash0_position = self.pwh.sash_coord(0)[0]
            sash2_position = self.pwh.sash_coord(2)[0]
            total_treeview_width = self.get_total_column_width()
            max_sash = sash0_position + total_treeview_width + self.file_manager.fscrollbv.winfo_width() + 12
            if sash2_position > max_sash:
                self.pwh.sash_place(2, max_sash, 1)
            self.pwh.after(1, self.restrict_sash)

    def switch_view(self, selected, od=False):
        return self._get_ui_state_manager().switch_view(selected, od)

    def on_enter(self, event, label, bg):
        return self._get_event_manager().on_enter(event, label, bg)

    def on_leave(self, event, label):
        return self._get_event_manager().on_leave(event, label)

    def change_color(self, hex_color, saturation_factor=0.2, brightness_factor=-0.2, lighten=True):
        return self._get_theme_manager().change_color(hex_color, saturation_factor, brightness_factor, lighten)

    def update_theme_colors(self, event=None):
        return self._get_theme_manager().update_theme_colors(event)

    def bind_events(self, widget, enter_func, leave_func, click_func):
        return self._get_event_manager().bind_events(widget, enter_func, leave_func, click_func)

    def unbind_events(self, widget):
        return self._get_event_manager().unbind_events(widget)
