"""Treeview headings, columns, tags, and layout for OneDriveExplorer."""

import json


class TreeviewConfiguration:
    def __init__(self, manager, menu_data, settings_path="ode.settings"):
        self.manager = manager
        self.menu_data = menu_data
        self.settings_path = settings_path

    def __getattr__(self, name):
        return getattr(self.manager, name)

    def configure_treeview(self):
        self.tv2.heading('#0', text=' Name', command=lambda c='#0': self.sort_treeviews_mixed(self.tv2, self.tv3, c, True), anchor='w')
        self.tv2.column('#0', minwidth=80, width=170, stretch=True, anchor='w')
        self.tv3.heading('#0', text=' Status', anchor='w')
        self.tv3.heading('Date_created', text=' Date_created', command=lambda c='Date_created': self.sort_treeviews_mixed(self.tv3, self.tv2, c, False), anchor='w')
        self.tv3.heading('Date_accessed', text=' Date_accessed', command=lambda c='Date_accessed': self.sort_treeviews_mixed(self.tv3, self.tv2, c, False), anchor='w')
        self.tv3.heading('Date_modified', text=' Date_modified', command=lambda c='Date_modified': self.sort_treeviews_mixed(self.tv3, self.tv2, c, False), anchor='w')
        self.tv3.heading('Size', text=' Size', command=lambda c='Size': self.sort_treeviews_mixed(self.tv3, self.tv2, c, False), anchor='w')
        self.tv3.column('#0', minwidth=80, width=100, stretch=False, anchor='w')
        self.tv3.column('Date_created', minwidth=120, width=120, stretch=False, anchor='w')
        self.tv3.column('Date_accessed', minwidth=120, width=120, stretch=False, anchor='w')
        self.tv3.column('Date_modified', minwidth=120, width=120, stretch=False, anchor='w')
        self.tv3.column('Size', minwidth=70, width=80, stretch=False, anchor='e')

        self.tv3.grid(row=0, column=0, sticky="nsew")
        self.fscrollbv.grid(row=0, column=1, sticky="nsew")

        self.tab2.grid_rowconfigure(0, weight=1)
        self.tab2.grid_columnconfigure(0, weight=1)


    def configure_tags(self):
        self.tv2.tag_configure('red', foreground="red")
        self.tv3.tag_configure('red', foreground="red")


    def configure_columns(self):
        visableColumns = []
        if self.dateCreated.get():
            visableColumns.append("Date_created")
        if self.dateAccessed.get():
            visableColumns.append("Date_accessed")
        if self.dateModified.get():
            visableColumns.append("Date_modified")
        if self.size.get():
            visableColumns.append("Size")

        self.menu_data['Date_created'] = self.dateCreated.get()
        self.menu_data['Date_accessed'] = self.dateAccessed.get()
        self.menu_data['Date_modified'] = self.dateModified.get()
        self.menu_data['Size'] = self.size.get()

        with open(self.settings_path, "w") as jsonfile:
            json.dump(self.menu_data, jsonfile)

        self.tv3["displaycolumns"] = visableColumns


