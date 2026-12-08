"""GUI adapters around the shared OneDrive parsing workflow."""
import base64
import hashlib
import io
import json
import logging
import time
import keyboard
import pandas as pd
from PIL import ImageTk
from tkinter import filedialog, messagebox, ttk
from ode.evidence import get_ledger, summarise_failures
from ode.services import (
    AuxiliaryData, AuxiliaryResult, ExportOptions, ExportService,
    OneDriveParsingService, OneDriveResult, OneDriveWorkflow, ParserUIContext,
    ProfileService, WorkflowCallbacks, WorkflowOptions,
)
from ode.views import Hive, ThumbnailDataWindow
from .base import CommandContextMixin


def _thumbnail_tab_title(profile_name):
    return f"{profile_name} Thumbnails  " if profile_name else "Thumbnails  "


class ParsingCommandsMixin(CommandContextMixin):
    def _show_evidence_failures(self, since):
        """Tell the user about evidence failures recorded since ``since``.

        Failures are also written to the evidence manifest on export, but a
        user who never exports must still see that results may be incomplete.
        """
        dispatcher = getattr(self.ctx.managers, 'dispatcher', None)
        if dispatcher is not None and not dispatcher.on_tk_thread():
            dispatcher.post(self._show_evidence_failures, since)
            return
        failures = get_ledger().failures()[since:]
        if not failures:
            return
        lines = summarise_failures(failures)
        shown = '\n'.join(lines[:10])
        if len(lines) > 10:
            shown += f'\n... and {len(lines) - 10} more (see Messages and the evidence manifest)'
        messagebox.showwarning(
            'Evidence problems',
            f'{len(lines)} evidence problem(s) were recorded; results may be incomplete.\n\n{shown}')

    def live_system(self, menu):
        failures_before = len(get_ledger().failures())
        self.widgets_disable()
        self.clear_search()
        self.search_entry.delete(0, 'end')
        self.search_entry.configure(state='disabled')
        self.search_entry.configure(cursor='arrow')
        self.breadcrumb.clear()
        self.file_manager.tv2.delete(*self.file_manager.tv2.get_children())
        self.file_manager.tv3.delete(*self.file_manager.tv3.get_children())
        self._gui_status('Searching for OneDrive. Please wait...')
        _workflow, _parsing, profiles, _exporter = self._get_gui_services()
        live_profiles = profiles.discover_live(status=self._gui_status)
        for live_profile in live_profiles:
            self.reghive = live_profile.registry_hive or ''
            self.recbin = live_profile.recycle_bin or ''
            if self._gui_context is not None:
                self._gui_context.state.registry_hive = self.reghive
                self._gui_context.state.recycle_bin = self.recbin
            self.start_parsing('Profile', live_profile.path, self.reghive, self.recbin, True, live_profile.profile, live_profile.user)
        self.reghive = ''
        self.recbin = ''
        if self._gui_context is not None:
            self._gui_context.state.registry_hive = ''
            self._gui_context.state.recycle_bin = ''
        self.pb.stop()
        self.pb.configure(mode='determinate')
        self.message['text'] = len(self.log_capture_string.getvalue().split('\n')) - 1
        log_text = self.log_capture_string.getvalue()
        if 'INFO,' in log_text:
            self.message['background'] = ''
            self.message['foreground'] = ''
        if 'WARNING,' in log_text:
            self.message['background'] = 'yellow'
            self.message['foreground'] = 'black'
        if 'ERROR,' in log_text:
            self.message['background'] = 'red'
            self.message['foreground'] = ''
        self.value_label['text'] = 'All jobs complete'
        self.widgets_normal()
        self._show_evidence_failures(failures_before)
        if len(self.tv_frame.tabs()) > 1:
            self.odlmenu.entryconfig('Unload all ODL logs', state='normal')
            self.projmenu.entryconfig('Save', state='normal')
            self.root.bind('<Alt-s>', lambda event=None: self.project_manager.save())
            self.projmenu.entryconfig('SaveAs', state='normal')

    def open_profile(self, menu):
        reghive = ''
        recbin = ''
        folder_name = filedialog.askdirectory(initialdir='/', title='Open Profile folder')
        if folder_name:
            if keyboard.is_pressed('shift') or self.menu_data['hive']:
                pass
            else:
                dialog = Hive(self.root, self.application_path, self.reg_img, self.trash_img)
                self.root.wait_window(dialog.win)
                reghive = dialog.reghive
                recbin = dialog.recbin
            x = menu.entrycget(0, 'label')
            self.message.unbind('<Double-Button-1>', self.bind_id)
            self.run_background(self.start_parsing, x, folder_name, reghive, recbin)

    def save_settings(self):
        self.menu_data['theme'] = ttk.Style().theme_use()
        with open('ode.settings', 'w') as jsonfile:
            json.dump(self.menu_data, jsonfile)

    def _set_gui_status(self, text):
        try:
            self.pb.configure(mode='indeterminate')
            self.pb.start()
        except Exception:
            pass
        try:
            self.value_label['text'] = text
        except Exception:
            pass

    def _gui_status(self, text):
        """Show an indeterminate workflow stage without worker-thread Tk calls."""
        progress = getattr(self.ctx.managers, 'progress', None)
        if progress is not None:
            progress.status(text)
            return
        dispatcher = getattr(self.ctx.managers, 'dispatcher', None)
        if dispatcher is not None and not dispatcher.on_tk_thread():
            dispatcher.post(self._set_gui_status, text)
            return
        self._set_gui_status(text)

    def _gui_progress(self, total, count, status):
        """Show determinate parser progress through the central GUI controller."""
        progress = getattr(self.ctx.managers, 'progress', None)
        if progress is not None:
            progress.progress(total, count, status)
            return
        dispatcher = getattr(self.ctx.managers, 'dispatcher', None)
        if dispatcher is not None and not dispatcher.on_tk_thread():
            dispatcher.post(self._apply_gui_progress, total, count, status)
            return
        self._apply_gui_progress(total, count, status)

    def _apply_gui_progress(self, total, count, status):
        try:
            percent = 0.0 if not total else round(100.0 * count / float(total), 1)
            self.pb.stop()
            self.pb.configure(mode='determinate', maximum=100)
            self.pb['value'] = percent
            self.value_label['text'] = f'{status} {percent}%'
        except Exception:
            pass

    def _gui_export_options(self):
        return ExportOptions(output_dir=self.menu_data['path'], csv=bool(self.menu_data['csv']), html=bool(self.menu_data['html']), json=bool(self.menu_data['json']), pretty=bool(self.menu_data['pretty']), default_csv=False)

    def _get_gui_services(self):
        if self._gui_parsing_service is None:
            self._gui_parsing_service = OneDriveParsingService()
        if self._gui_profile_service is None:
            self._gui_profile_service = ProfileService()
        if self._gui_export_service is None:
            self._gui_export_service = ExportService(status=self._gui_status)
        if self._gui_workflow is None:
            self._gui_workflow = OneDriveWorkflow(parsing=self._gui_parsing_service, profiles=self._gui_profile_service, callbacks=WorkflowCallbacks(status=self._gui_status, result=self._gui_result, auxiliary=self._gui_auxiliary, log_source=self._gui_log_source))
        return (self._gui_workflow, self._gui_parsing_service, self._gui_profile_service, self._gui_export_service)

    def _cache_thumbnail_images(self, thumbnail_window):
        progress = getattr(self.ctx.managers, 'progress', None)
        total = len(thumbnail_window.thumbnail_images)
        last_percent = -1
        for position, item in enumerate(thumbnail_window.thumbnail_images, start=1):
            image = ImageTk.getimage(item)
            fp = io.BytesIO()
            image.save(fp, 'PNG')
            digest = hashlib.sha1(fp.getvalue()).hexdigest()
            if digest not in self.s_image:
                self.s_image[digest] = item

            if progress is not None and total:
                percent = int(100.0 * position / total)
                if percent != last_percent:
                    last_percent = percent
                    progress.progress_now(
                        total,
                        position,
                        'Caching thumbnail images. Please wait....',
                    )

    def _render_gui_auxiliary(self, event):
        """Render auxiliary profile data on the Tk thread."""
        auxiliary = event.data
        name = event.name
        progress = getattr(self.ctx.managers, 'progress', None)
        render_progress = progress.progress_now if progress is not None else None
        if auxiliary.file_usage is not None and (not auxiliary.file_usage.empty):
            self.fus.df_data = auxiliary.file_usage.copy()
            self.fus.json_data = auxiliary.file_usage_json
            self.file_usage_frame.set_data(
                self.fus.df_data,
                name or None,
                progress_callback=render_progress,
            )
        if auxiliary.thumbnails is not None and (not auxiliary.thumbnails.empty):
            self.od_thumbnails.df = auxiliary.thumbnails.copy()
            thumbnail = ThumbnailDataWindow(
                self.tv_frame,
                self.od_thumbnails.df,
                self.application_path + '/Images/titles/OneDrive.ico',
                profile_name=name or None,
                progress_callback=render_progress,
            )
            self.tv_frame.add(thumbnail, text=_thumbnail_tab_title(name))
            thumbnail._ode_search_key = str(thumbnail)
            thumbnail._ode_tab_id = self.tv_frame.tabs()[-1]
            self.ctx.state.thumbnail_dataframes[thumbnail._ode_search_key] = {
                "dataframe": thumbnail.df,
                "window": thumbnail,
                "profile_name": name or None,
                "tab_id": thumbnail._ode_tab_id,
            }
            self._cache_thumbnail_images(thumbnail)
        self.fus.df_data = pd.DataFrame()
        self.fus.json_data = None
        self.od_thumbnails.df = pd.DataFrame()

    def _gui_auxiliary(self, event):
        """Display/export auxiliary data emitted by the shared workflow."""
        _, _, _, exporter = self._get_gui_services()
        if event.export and self._gui_export_options().enabled:
            exporter.export_auxiliary(event.data, event.name, self._gui_export_options())

        dispatcher = getattr(self.ctx.managers, 'dispatcher', None)
        if dispatcher is not None and not dispatcher.on_tk_thread():
            dispatcher.call(self._render_gui_auxiliary, event)
        else:
            self._render_gui_auxiliary(event)

    def _render_gui_result(self, result):
        """Render a parsed OneDrive result on the Tk thread."""
        self._gui_status('Building tree. Please wait...')
        if result.cache:
            self.parent_child(result.cache, None, result.account or result.cache.get('Account'))
        elapsed = format(time.time() - self._gui_parse_started, '.4f')
        self.value_label['text'] = f'{result.file_count} file(s) - {result.deleted_count} deleted, {result.folder_count} folder(s) in {elapsed} seconds'
        logging.info('%s: %s file(s) - %s deleted, %s folder(s) in %s seconds', result.name, result.file_count, result.deleted_count, result.folder_count, elapsed)

    def _gui_result(self, result, auxiliary):
        """Export in the worker and render the result on the Tk thread."""
        _, _, _, exporter = self._get_gui_services()
        if not result.source_kind.endswith(':no-export') and self._gui_export_options().enabled:
            exporter.export(result, auxiliary, self._gui_export_options())

        dispatcher = getattr(self.ctx.managers, 'dispatcher', None)
        if dispatcher is not None and not dispatcher.on_tk_thread():
            dispatcher.call(self._render_gui_result, result)
        else:
            self._render_gui_result(result)

    def _gui_log_source(self, folder_name, pname):
        """Parse profile logs in the workflow thread; render the tab on Tk."""
        self._gui_status(f'Parsing log files for {pname}. Please wait....')
        result = self.log_manager.parse_profile_source(folder_name, pname)
        dispatcher = getattr(self.ctx.managers, 'dispatcher', None)
        if dispatcher is not None and not dispatcher.on_tk_thread():
            dispatcher.call(self.log_manager.render_profile_result, result)
        else:
            self.log_manager.render_profile_result(result)

    def _finish_parsing_ui(self, live=False):
        dispatcher = getattr(self.ctx.managers, 'dispatcher', None)
        if dispatcher is not None and not dispatcher.on_tk_thread():
            dispatcher.post(self._finish_parsing_ui, live)
            return

        progress = getattr(self.ctx.managers, 'progress', None)
        if progress is not None:
            progress.reset()
        else:
            try:
                self.pb.stop()
                self.pb['value'] = 0
                self.pb.configure(mode='determinate')
            except Exception:
                pass
        if len(self.tv.get_children()) > 0:
            self.odsmenu.entryconfig('Unload all files', state='normal')
            self.projmenu.entryconfig('Save', state='normal')
            self.root.bind('<Alt-s>', lambda event=None: self.project_manager.save())
            self.projmenu.entryconfig('SaveAs', state='normal')
            self.file_menu.entryconfig("Export 'OneDrive Folders'", state='normal')
        mcount = len(self.log_capture_string.getvalue().split('\n')) - 1
        self.message['text'] = mcount
        log_text = self.log_capture_string.getvalue()
        if 'INFO,' in log_text:
            self.message['background'] = ''
            self.message['foreground'] = ''
        if 'WARNING,' in log_text:
            self.message['background'] = 'yellow'
            self.message['foreground'] = 'black'
        if 'ERROR,' in log_text:
            self.message['background'] = 'red'
            self.message['foreground'] = ''
        if not live:
            self.widgets_normal()
        if len(self.tv_frame.tabs()) > 1:
            self.odlmenu.entryconfig('Unload all ODL logs', state='normal')
            self.projmenu.entryconfig('Save', state='normal')
            self.root.bind('<Alt-s>', lambda event=None: self.project_manager.save())
            self.projmenu.entryconfig('SaveAs', state='normal')

    def _prepare_parsing_ui(self, live=False):
        """Prepare the GUI for parsing; must run on the Tk thread."""
        self.switch_view(self.od_btn, True)
        self.breadcrumb.clear()
        if len(self.tv.selection()) > 0:
            self.tv.selection_remove(self.tv.selection()[0])
            self.popup_manager.close_children('')
            self.file_manager.tv2.delete(*self.file_manager.tv2.get_children())
            self.file_manager.tv3.delete(*self.file_manager.tv3.get_children())
        self.search_entry.delete(0, 'end')
        self.search_entry.state(['invalid'])
        self.search_entry.configure(state='disabled')
        self.search_entry.configure(cursor='arrow')
        self.clear_search()
        self.projmenu.entryconfig('Load', state='disable')
        self.root.unbind('<Alt-KeyPress-2>')
        if not live:
            self.widgets_disable()

    def start_parsing(self, x, filename=False, reghive=False, recbin=False, live=False, live_profile=False, user=False):
        """GUI adapter for the shared parsing workflow.

        Source discovery, parser sequencing, profile handling and export behavior are
        implemented in ``ode.services`` and are also used by the command line.
        """
        dispatcher = getattr(self.ctx.managers, 'dispatcher', None)
        if dispatcher is not None and not dispatcher.on_tk_thread():
            dispatcher.call(self._prepare_parsing_ui, live)
        else:
            self._prepare_parsing_ui(live)
        self._gui_parse_started = time.time()
        failures_before = len(get_ledger().failures())
        workflow, _parsing, profiles, _exporter = self._get_gui_services()
        ui = ParserUIContext(gui=True, progress_callback=self._gui_progress)
        try:
            resolved_hive = profiles.resolve_registry_hive(reghive, self._gui_status) if reghive else reghive
            options = WorkflowOptions(registry_hive=resolved_hive, recycle_bin=recbin, legacy=bool(self.menu_data['legacy']), parse_logs=bool(self.menu_data['odl']), ui=ui)
            if x == 'loose':
                sources = {'settings_dat': filename.get('*.dat *.dat.previous', ''), 'sync_engine': filename.get('SyncEngineDatabase.db', ''), 'safe_delete': filename.get('SafeDelete.db', ''), 'list_sync': filename.get('Microsoft.ListSync.db', ''), 'files_on_demand': filename.get('Microsoft.FilesOnDemand.db', ''), 'file_usage': filename.get('Microsoft.FileUsageSync.db', ''), 'thumbnails': filename.get('Microsoft.ListSync.Thumbnails.db', '')}
                workflow.parse_loose(sources, options)
            elif x == 'Profile':
                if live and live_profile is not False:
                    workflow.parse_profile(live_profile, options, user=user)
                else:
                    workflow.parse_profile_path(filename, options, user=user)
                if dispatcher is not None and not dispatcher.on_tk_thread():
                    dispatcher.call(self.value_label.configure, text='Profile complete')
                else:
                    self.value_label['text'] = 'Profile complete'
            elif x == 'Import CSV':
                for key, path in filename.items():
                    if key in ('_FileUsageSync.csv', '_thumbnails.csv') or not path:
                        continue
                    workflow.parse_import_csv(path, options)
            elif x == 'Import JSON':
                if filename.name.lower().endswith('_thumbnails.json'):
                    data = pd.read_json(filename)
                    data['thumbnail'] = data['thumbnail'].apply(lambda value: base64.b64decode(value) if pd.notna(value) else None)
                    self._gui_auxiliary(AuxiliaryResult(AuxiliaryData(thumbnails=data), '', export=False))
                else:
                    cache = json.load(filename)
                    self._gui_status('Building tree. Please wait...')
                    self.parent_child(cache, account=cache.get('Account'))
                    self.value_label['text'] = f"Imported {filename.name} in {format(time.time() - self._gui_parse_started, '.4f')} seconds"
            elif x == 'Project':
                pass
            else:
                path = filename.replace('/', '\\') if isinstance(filename, str) else filename
                logging.warning('Unable to parse %s.', path)
                self.value_label['text'] = f'Unable to parse {path}.'
        finally:
            self._finish_parsing_ui(live=live)
            if not live:
                # live_system reports once for all profiles when it finishes.
                self._show_evidence_failures(failures_before)

    def parse_results(self, od_settings, filename, key, start, x, reghive, recbin, od_list_sync, od_fod, gui, pb, value_label, save=True):
        """Compatibility wrapper around the shared parsing service."""
        self._gui_parse_started = start
        _workflow, parsing, _profiles, _exporter = self._get_gui_services()
        result = parsing.build_result(od_settings, filename, key, registry_hive=reghive, recycle_bin=recbin, list_sync=od_list_sync, files_on_demand=od_fod, ui=ParserUIContext(gui=gui, progress_bar=pb, value_label=value_label))
        if result is not None:
            if not save:
                result.source_kind = f'{result.source_kind}:no-export'
            self._gui_result(result, AuxiliaryData())
        return result

    def od_counts(self, filename, df, rbin_df, start, x):
        """Compatibility count helper retained for extensions/importers."""
        file_count = df['Type'].isin(['File', 'Document']).sum() if df is not None and (not df.empty) else 0
        folder_count = df['Type'].value_counts().get('Folder', 0) if df is not None and (not df.empty) else 0
        del_count = len(rbin_df) if rbin_df is not None and (not rbin_df.empty) else 0
        elapsed = format(time.time() - start, '.4f')
        self.value_label['text'] = f'{file_count} file(s) - {del_count} deleted, {folder_count} folder(s) in {elapsed} seconds'
        logging.info('%s: %s file(s) - %s deleted, %s folder(s) in %s seconds', filename, file_count, del_count, folder_count, elapsed)

    def save_output(self, cache, df, rbin_df, name):
        """Compatibility export wrapper using the shared ExportService."""
        _, _, _, exporter = self._get_gui_services()
        result = OneDriveResult(cache=cache, df=df, rbin_df=rbin_df, name=name, source=name)
        auxiliary = AuxiliaryData(file_usage=self.fus.df_data.copy(), file_usage_json=self.fus.json_data, thumbnails=self.od_thumbnails.df.copy())
        exporter.export(result, auxiliary, self._gui_export_options())
        self.value_label['text'] = 'Complete'
