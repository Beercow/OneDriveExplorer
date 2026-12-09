import tkinter as tk

from ode.evidence import get_ledger


class TreeManager:
    def __init__(self, dependencies):
        self._dependencies = dependencies

    def _get(self, name):
        return self._dependencies[name]()

    def delete_item_and_descendants(self, tree, item=''):
        self._get('root').update()
        children = tree.get_children(item)
        for child in children:
            if child in self._get('file_items'):
                for i in self._get('file_items')[child]:
                    self._get('root').after(0, self._get('tv').delete, i)
                del self._get('file_items')[child]
            self.delete_item_and_descendants(tree, child)

    def clear_all(self):
        # Unloading all files ends the GUI's current set of evidence, so the
        # manifest of the next export must not list files from it.
        get_ledger().reset()
        self._get('value_label')['text'] = ''
        self._get('widgets_disable')()
        self._get('clear_search')()
        self._get('breadcrumb').clear()
        self._get('tv').grid_forget()
        self._get('root').update_idletasks()
        self._get('file_manager').tv2.delete(*self._get('file_manager').tv2.get_children())
        self._get('file_manager').tv3.delete(*self._get('file_manager').tv3.get_children())
        self._get('details').config(state='normal')
        self._get('details').delete('1.0', tk.END)
        self._get('details').config(state='disable')
        self._get('odsmenu').entryconfig('Unload all files', state='disable')
        self._get('file_menu').entryconfig("Export 'OneDrive Folders'", state='disable')
        self._get('search_entry').delete(0, 'end')
        self._get('search_entry').configure(state='disabled')
        self._get('search_entry').configure(cursor='arrow')
        self._get('btn').configure(state='disabled')
        for tab_index in reversed(range(1, self._get('details_frame').tab_count())):
            self._get('details_frame').delete_tab(tab_index)
        self.delete_item_and_descendants(self._get('tv'))
        self._get('tv').delete(*self._get('tv').get_children())
        self._get('tv').grid(row=1, column=0, sticky='nsew')
        if len(self._get('tv').get_children()) == 0 and len(self._get('tv_frame').tabs()) == 1:
            self._get('projmenu').entryconfig('Save', state='disable')
            self._get('root').unbind('<Alt-s>')
            self._get('projmenu').entryconfig('SaveAs', state='disable')
            self._get('projmenu').entryconfig('Unload', state='disable')
            self._get('set_proj_name')(None)

    def json_count(self, item='', file_count=0, del_count=0, folder_count=0):
        children = self._get('tv').get_children(item)
        for child in children:
            values = self._get('tv').item(child, 'values')
            folder_count += any(('folderstatus:' in item.lower() for item in values))
            if child in self._get('file_items'):
                for i in self._get('file_items')[child]:
                    values = self._get('tv').item(i, 'values')
                    file_count += any(('filestatus:' in item.lower() for item in values))
                    del_count += any(('inrecyclebin:' in item.lower() for item in values))
            file_count, del_count, folder_count = self.json_count(item=child, file_count=file_count, del_count=del_count, folder_count=folder_count)
        return (file_count, del_count, folder_count)

