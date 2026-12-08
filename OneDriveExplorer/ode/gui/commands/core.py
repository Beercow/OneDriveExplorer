"""Core controller wrappers and error handling commands."""
import os
import sys
import traceback
from datetime import datetime
from tkinter import messagebox
from ode.app_meta import EMAIL, VERSION
from .base import CommandContextMixin

__email__ = EMAIL
__version__ = VERSION

class CoreCommandsMixin(CommandContextMixin):
    def report_callback_exception(self, exc, val, tb):
        error_msg = ''.join(traceback.format_exception(exc, val, tb))
        try:
            log_date = datetime.now().strftime('%Y-%m-%dT%H%M%S')
            log_file = os.path.join(self.error_log_path, f'ODE_error_{log_date}.log')
            with open(log_file, 'a', encoding='utf-8') as f:
                f.write('The following error has occured and ODE is shutting down.\n')
                f.write(f'For further assistance: {__email__}\n')
                f.write(f'OneDriveExplorer v{__version__}\n')
                f.write(error_msg + '\n')
        except Exception as file_err:
            print('Failed to write error to file:', file_err)
        messagebox.showerror('Unhandled Exception', f'See {log_file} for further assistance.\nAn error occurred:\n{error_msg}')
        self.root.quit()
        sys.exit(1)

    def thread_exception_handler(self, args):
        error_msg = ''.join(traceback.format_exception(args.exc_type, args.exc_value, args.exc_traceback))
        try:
            log_date = datetime.now().strftime('%Y-%m-%dT%H%M%S')
            log_file = os.path.join(self.error_log_path, f'ODE_error_{log_date}.log')
            with open(log_file, 'a', encoding='utf-8') as f:
                f.write('The following error has occured and ODE is shutting down.\n')
                f.write(f'For further assistance: {__email__}\n')
                f.write(f'OneDriveExplorer v{__version__}\n')
                f.write(error_msg + '\n')
        except Exception as file_err:
            print('Failed to write error to file:', file_err)
        messagebox.showerror('Thread Exception', f'See {log_file} for further assistance.\nA thread error occurred:\n{error_msg}')
        self.root.quit()
        sys.exit(1)

    def _set_theme_colors(self, new_bg, new_bgf, new_fgf):
        self.bg, self.bgf, self.fgf = (new_bg, new_bgf, new_fgf)
        if self._gui_context is not None:
            self._gui_context.runtime.bg = new_bg
            self._gui_context.runtime.bgf = new_bgf
            self._gui_context.runtime.fgf = new_fgf

    def pane_config(self):
        return self._get_theme_manager().pane_config()

    def fixed_map(self, option):
        return self._get_theme_manager().fixed_map(option)

    def search(self, item=''):
        return self._get_search_manager().search(item)

    def search_result(self):
        return self._get_search_manager().search_result()

    def search_result_selected(self, event):
        return self._get_search_manager().result_selected(event)

    def open_search_result(self, event):
        return self._get_search_manager().open_result(event)

    def clear_search(self):
        return self._get_search_manager().clear_search()

    def _set_tree_manager_proj_name(self, value):
        self.proj_name = value
        if self._gui_context is not None:
            self._gui_context.state.project_name = value

    def delete_item_and_descendants(self, tree, item=''):
        return self._get_tree_manager().delete_item_and_descendants(tree, item)

    def clear_all(self):
        return self._get_tree_manager().clear_all()

    def clear_tvr(self):
        return self._get_search_manager().clear_tvr()

    def json_count(self, item='', file_count=0, del_count=0, folder_count=0):
        return self._get_tree_manager().json_count(item, file_count, del_count, folder_count)

    def parent_child(self, d, parent_id=None, account=False):
        return self._get_tree_builder().parent_child(d, parent_id, account)
