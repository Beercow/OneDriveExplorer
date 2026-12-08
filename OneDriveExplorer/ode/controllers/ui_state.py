"""Widget state and view switching extracted from the main GUI."""

import tkinter as tk

class UIStateManager:

    def __init__(self, dependencies):
        self._dependencies = dependencies

    def _get(self, name):
        return self._dependencies[name]()

    def widgets_disable(self):
        tabs = self._get('tb').tabs()
        for i, item in enumerate(tabs):
            if str(item).endswith('!frame'):
                continue
            self._get('tb').tab(item, state='disable')
        info_frame = self._get('infoFrame')
        try:
            info_frame.unbind('<Configure>')
        except Exception:
            pass
        for item in info_frame.winfo_children():
            if '.!notebook.!frame.' in str(item):
                item.destroy()
        self._get('details').config(state='normal')
        self._get('details').delete('1.0', tk.END)
        self._get('details').config(state='disable')
        self._get('menubar').entryconfig('File', state='disabled')
        self._get('menubar').entryconfig('Options', state='disabled')
        self._get('menubar').entryconfig('View', state='disabled')
        self._get('menubar').entryconfig('Help', state='disabled')
        self._get('btn').configure(state='disabled')
        for tab_index in reversed(range(1, self._get('details_frame').tab_count())):
            self._get('details_frame').delete_tab(tab_index)
        self._get('tv').grid_forget()
        self._get('unbind_events')(self._get('od_btn'))
        self._get('od_btn').config(state='disable')
        self._get('unbind_events')(self._get('email_btn'))
        self._get('email_btn').config(state='disable')
        self._get('unbind_events')(self._get('t_meeting_btn'))
        self._get('t_meeting_btn').config(state='disable')
        self._get('unbind_events')(self._get('event_btn'))
        self._get('event_btn').config(state='disable')
        self._get('unbind_events')(self._get('chat_btn'))
        self._get('chat_btn').config(state='disable')
        self._get('unbind_events')(self._get('notes_btn'))
        self._get('notes_btn').config(state='disable')
        self._get('unbind_events')(self._get('sp_btn'))
        self._get('sp_btn').config(state='disable')

    def widgets_normal(self):
        tabs = self._get('tb').tabs()
        for i, item in enumerate(tabs):
            if str(item).endswith('!frame'):
                continue
            self._get('tb').tab(item, state='normal')
        self._get('rebind')()
        self._get('menubar').entryconfig('File', state='normal')
        self._get('menubar').entryconfig('Options', state='normal')
        self._get('menubar').entryconfig('View', state='normal')
        self._get('menubar').entryconfig('Help', state='normal')
        if self._get('has_searchable_data'):
            self._get('search_entry').configure(state='normal')
            self._get('search_entry').configure(cursor='xterm')
            self._get('btn').configure(state='normal')
        self._get('tv').grid(row=1, column=0, sticky='nsew')
        self._get('bind_events')(self._get('od_btn'), self._get('on_enter'), self._get('on_leave'), lambda event: self.switch_view(self._get('od_btn'), True))
        self._get('od_btn').config(state='normal')
        if self._get('file_usage_frame').has_content('email'):
            self._get('bind_events')(self._get('email_btn'), self._get('on_enter'), self._get('on_leave'), lambda event: [self.switch_view(self._get('email_btn')), self._get('file_usage_frame').show_emails_list()])
            self._get('email_btn').config(state='normal')
        if self._get('file_usage_frame').has_content('meeting'):
            self._get('bind_events')(self._get('t_meeting_btn'), self._get('on_enter'), self._get('on_leave'), lambda event: [self.switch_view(self._get('t_meeting_btn')), self._get('file_usage_frame').show_meetings_list()])
            self._get('t_meeting_btn').config(state='normal')
        if self._get('file_usage_frame').has_content('event'):
            self._get('bind_events')(self._get('event_btn'), self._get('on_enter'), self._get('on_leave'), lambda event: [self.switch_view(self._get('event_btn')), self._get('file_usage_frame').show_events_list()])
            self._get('event_btn').config(state='normal')
        if self._get('file_usage_frame').has_content('chat'):
            self._get('bind_events')(self._get('chat_btn'), self._get('on_enter'), self._get('on_leave'), lambda event: [self.switch_view(self._get('chat_btn')), self._get('file_usage_frame').show_chats_list()])
            self._get('chat_btn').config(state='normal')
        if self._get('file_usage_frame').has_content('notes'):
            self._get('bind_events')(self._get('notes_btn'), self._get('on_enter'), self._get('on_leave'), lambda event: [self.switch_view(self._get('notes_btn')), self._get('file_usage_frame').show_notes_list()])
            self._get('notes_btn').config(state='normal')
        if self._get('file_usage_frame').has_content('sharepoint'):
            self._get('bind_events')(self._get('sp_btn'), self._get('on_enter'), self._get('on_leave'), lambda event: [self.switch_view(self._get('sp_btn')), self._get('file_usage_frame').show_sp_list()])
            self._get('sp_btn').config(state='normal')

    def _pane_is_visible(self, widget):
        try:
            return str(widget) in {str(pane) for pane in self._get('pwv').panes()}
        except Exception:
            return False

    def sync_onedrive_info_pane(self):
        """Show Log Entries only for the OneDrive Folders notebook tab."""
        tv_frame = self._get('tv_frame')
        info_notebook = self._get('infoNB')
        tv_visible = self._pane_is_visible(tv_frame)

        try:
            folders_selected = tv_frame.index('current') == 0
        except Exception:
            folders_selected = False

        should_show = tv_visible and folders_selected
        info_visible = self._pane_is_visible(info_notebook)

        if should_show and not info_visible:
            self._get('pwv').add(info_notebook, minsize=100)
        elif not should_show and info_visible:
            self._get('pwv').remove(info_notebook)

        return should_show

    def switch_view(self, selected, od=False):
        self._get('separator').grid_forget()
        self._get('separator').grid(row=selected.grid_info()['row'], column=0, sticky='ns')
        if od:
            if self._pane_is_visible(self._get('file_usage_frame')):
                self._get('pwv').remove(self._get('file_usage_frame'))
            if not self._pane_is_visible(self._get('tv_frame')):
                self._get('pwv').add(self._get('tv_frame'), minsize=100)
            self.sync_onedrive_info_pane()
        else:
            if self._pane_is_visible(self._get('tv_frame')):
                self._get('pwv').remove(self._get('tv_frame'))
            if self._pane_is_visible(self._get('infoNB')):
                self._get('pwv').remove(self._get('infoNB'))
            if not self._pane_is_visible(self._get('file_usage_frame')):
                self._get('pwv').add(self._get('file_usage_frame'))
