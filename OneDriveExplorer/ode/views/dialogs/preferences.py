import json
import os
import tkinter as tk
from tkinter import filedialog, messagebox, ttk


class Preferences:
    """Preferences dialog for OneDriveExplorer."""

    def __init__(
        self,
        root,
        menu_data,
        application_path,
        file_menu=None,
        info_frame=None,
    ):
        self.root = root
        self.menu_data = menu_data
        self.application_path = application_path
        self.file_menu = file_menu
        self.info_frame = info_frame

        self.load_menu_data()
        self.create_preferences_window()

    def load_menu_data(self):
        """Load current preference values into Tkinter variables."""
        self.json_save = tk.BooleanVar(
            value=self.menu_data['json']
        )
        self.json_pretty = tk.BooleanVar(
            value=self.menu_data['pretty']
        )
        self.csv_save = tk.BooleanVar(
            value=self.menu_data['csv']
        )
        self.html_save = tk.BooleanVar(
            value=self.menu_data['html']
        )
        self.odl = tk.BooleanVar(
            value=self.menu_data['odl']
        )
        self.odl_cor = tk.BooleanVar(
            value=self.menu_data['odl_cor']
        )
        self.odl_save = tk.BooleanVar(
            value=self.menu_data['odl_save']
        )
        workers_value = self.menu_data.get('odl_workers', 0)
        self.odl_workers = tk.StringVar(
            value='Auto' if not workers_value else str(workers_value)
        )
        self.odl_parallel = tk.StringVar(
            value=str(self.menu_data.get('odl_parallel', 'auto')).title()
        )
        self.auto_path = tk.StringVar(
            value=self.menu_data['path']
        )
        self.skip_hive = tk.BooleanVar(
            value=self.menu_data['hive']
        )
        self.legacy = tk.BooleanVar(
            value=self.menu_data['legacy']
        )

    def create_preferences_window(self):
        """Create the preferences window."""
        self.win = tk.Toplevel(self.root)
        self.setup_window()
        self.create_widgets()

    def setup_window(self):
        """Configure the preferences window."""
        self.win.wm_transient(self.root)
        self.win.title("Preferences")
        self.win.iconbitmap(
            self.application_path + '/Images/titles/controls.ico'
        )
        self.win.grab_set()
        self.win.focus_force()
        self.win.resizable(False, False)
        self.win.protocol("WM_DELETE_WINDOW", self.__callback)

    def create_widgets(self):
        """Create all preferences widgets."""
        self.frame = ttk.Frame(self.win)
        self.inner_frame = ttk.Frame(
            self.frame,
            relief='groove',
            padding=5
        )
        self.select_frame = ttk.LabelFrame(
            self.inner_frame,
            text="<UserCid>.dat/SQLite output"
        )
        self.path_frame = ttk.Frame(self.inner_frame)
        self.other_frame = ttk.Frame(self.inner_frame)
        self.odl_frame = ttk.LabelFrame(
            self.inner_frame,
            text="ODL settings"
        )
        self.exit_frame = ttk.Frame(self.inner_frame)

        self.setup_grid_layout()
        self.create_checkbuttons()
        self.create_path_entry()
        self.create_buttons()
        self.disable_widgets()
        self.sync_windows()

        self.root.bind('<Configure>', self.sync_windows)
        self.win.bind('<Configure>', self.sync_windows)

    def setup_grid_layout(self):
        """Configure the preferences window grid."""
        for i in range(5):
            self.inner_frame.grid_rowconfigure(i, weight=1)
            self.inner_frame.grid_columnconfigure(i, weight=1)

        self.frame.grid(
            row=0,
            column=0,
            sticky="nsew"
        )
        self.inner_frame.grid(
            row=0,
            column=0,
            padx=5,
            pady=5,
            sticky="nsew"
        )
        self.select_frame.grid(
            row=0,
            column=0,
            sticky="nsew"
        )
        self.odl_frame.grid(
            row=1,
            column=0,
            pady=25,
            sticky="nsew"
        )
        self.path_frame.grid(
            row=2,
            column=0,
            pady=(0, 25),
            sticky="nsew"
        )
        self.other_frame.grid(
            row=3,
            column=0,
            pady=(0, 25),
            sticky="nsew"
        )
        self.exit_frame.grid(
            row=4,
            column=0,
            sticky="nsew"
        )

    def create_checkbuttons(self):
        """Create preference checkbuttons."""
        self.auto_json = ttk.Checkbutton(
            self.select_frame,
            text="Auto Save to JSON",
            var=self.json_save,
            offvalue=False,
            onvalue=True,
            takefocus=False,
            command=self.pretty_config
        )
        self.pretty = ttk.Checkbutton(
            self.select_frame,
            text="--pretty",
            var=self.json_pretty,
            offvalue=False,
            onvalue=True,
            takefocus=False
        )
        self.auto_csv = ttk.Checkbutton(
            self.select_frame,
            text="Auto Save to CSV",
            var=self.csv_save,
            offvalue=False,
            onvalue=True,
            takefocus=False
        )
        self.auto_html = ttk.Checkbutton(
            self.select_frame,
            text="Auto Save to HTML",
            var=self.html_save,
            offvalue=False,
            onvalue=True,
            takefocus=False
        )
        self.en_odl = ttk.Checkbutton(
            self.odl_frame,
            text="Enable ODL log parsing",
            var=self.odl,
            offvalue=False,
            onvalue=True,
            takefocus=False,
            command=self.odl_config
        )
        self.en_cor = ttk.Checkbutton(
            self.odl_frame,
            text="Enable ODL log correlation",
            var=self.odl_cor,
            offvalue=False,
            onvalue=True,
            takefocus=False
        )
        self.auto_odl = ttk.Checkbutton(
            self.odl_frame,
            text="Auto Save ODL",
            var=self.odl_save,
            offvalue=False,
            onvalue=True,
            takefocus=False
        )
        self.workers_label = ttk.Label(self.odl_frame, text="Workers")
        worker_values = ['Auto'] + [str(i) for i in range(1, 13)]
        self.workers_combo = ttk.Combobox(
            self.odl_frame,
            width=7,
            textvariable=self.odl_workers,
            values=worker_values,
            state='normal'
        )
        self.parallel_label = ttk.Label(self.odl_frame, text="Parallel")
        self.parallel_combo = ttk.Combobox(
            self.odl_frame,
            width=8,
            textvariable=self.odl_parallel,
            values=('Auto', 'On', 'Off'),
            state='readonly'
        )
        self.tuning_hint = ttk.Label(
            self.odl_frame, text="Auto selects from CPU, memory, and ODL workload."
        )
        self.reghive = ttk.Checkbutton(
            self.other_frame,
            text="Disable loading user hive dialog",
            var=self.skip_hive,
            offvalue=False,
            onvalue=True,
            takefocus=False
        )
        self.en_legacy = ttk.Checkbutton(
            self.other_frame,
            text="Enable legacy <UserCid>.dat parser",
            var=self.legacy,
            offvalue=False,
            onvalue=True,
            takefocus=False
        )

        self.auto_json.grid(
            row=0,
            column=0,
            padx=5
        )
        self.pretty.grid(
            row=0,
            column=1,
            sticky="w"
        )
        self.auto_csv.grid(
            row=1,
            column=0,
            columnspan=2,
            padx=5,
            sticky="w"
        )
        self.auto_html.grid(
            row=2,
            column=0,
            columnspan=2,
            padx=5,
            sticky="w"
        )
        self.en_odl.grid(
            row=0,
            column=0,
            padx=5,
            sticky="w"
        )
        self.en_cor.grid(
            row=1,
            column=0,
            padx=(15, 5),
            sticky="w"
        )
        self.auto_odl.grid(
            row=2,
            column=0,
            padx=5,
            sticky="w"
        )
        self.workers_label.grid(
            row=3,
            column=0,
            padx=(15, 5),
            pady=(6, 0),
            sticky="w"
        )
        self.workers_combo.grid(
            row=3,
            column=1,
            padx=5,
            pady=(6, 0),
            sticky="w"
        )
        self.parallel_label.grid(
            row=4,
            column=0,
            padx=(15, 5),
            pady=(4, 0),
            sticky="w"
        )
        self.parallel_combo.grid(
            row=4,
            column=1,
            padx=5,
            pady=(4, 0),
            sticky="w"
        )
        self.tuning_hint.grid(
            row=5,
            column=0,
            columnspan=3,
            padx=(15, 5),
            pady=(4, 0),
            sticky="w"
        )
        self.reghive.grid(
            row=0,
            column=2,
            padx=5,
            sticky="w"
        )
        self.en_legacy.grid(
            row=1,
            column=2,
            padx=5,
            sticky="w"
        )

    def create_path_entry(self):
        """Create the auto-save path controls."""
        self.label = ttk.Label(
            self.path_frame,
            text="Auto Save Path"
        )
        self.save_path = ttk.Entry(
            self.path_frame,
            width=30,
            textvariable=self.auto_path,
            exportselection=0
        )
        self.btn = ttk.Button(
            self.path_frame,
            text='...',
            width=3,
            takefocus=False,
            command=self.select_dir
        )

        self.label.grid(
            row=0,
            column=0,
            padx=5,
            sticky="w"
        )
        self.save_path.grid(row=0, column=1)
        self.btn.grid(
            row=0,
            column=2,
            padx=5
        )

    def create_buttons(self):
        """Create Save and Cancel buttons."""
        self.save = ttk.Button(
            self.exit_frame,
            text="Save",
            takefocus=False,
            command=self.save_pref
        )
        self.cancel = ttk.Button(
            self.exit_frame,
            text="Cancel",
            takefocus=False,
            command=self.close_pref
        )

        self.save.grid(
            row=0,
            column=0,
            pady=5,
            sticky="e"
        )
        self.cancel.grid(
            row=0,
            column=1,
            padx=5,
            pady=5,
            sticky="e"
        )

    def disable_widgets(self):
        """Disable controls based on current preferences."""
        if not self.menu_data['json']:
            self.pretty.configure(state="disabled")

        if not self.menu_data['odl']:
            self.en_cor.configure(state="disabled")
            self.auto_odl.configure(state="disabled")
            self.workers_combo.configure(state="disabled")
            self.parallel_combo.configure(state="disabled")

    def sync_windows(self, event=None):
        """Keep the preferences window positioned relative to the root."""
        x = self.root.winfo_x()
        y = self.root.winfo_y()
        w = self.root.winfo_width()
        h = self.root.winfo_height()

        try:
            self.win.geometry(
                "+%d+%d" % (x + w / 4, y + h / 3)
            )
        except Exception:
            pass

    def pretty_config(self):
        """Enable or disable the JSON pretty-print option."""
        if self.json_save.get() is True:
            self.pretty.configure(state="normal")
        else:
            self.pretty.configure(state="disabled")
            self.json_pretty.set(False)

    def odl_config(self):
        """Enable or disable ODL-dependent options."""
        if self.odl.get() is True:
            self.en_cor.configure(state="normal")
            self.auto_odl.configure(state="normal")
            self.workers_combo.configure(state="normal")
            self.parallel_combo.configure(state="readonly")
        else:
            self.en_cor.configure(state="disabled")
            self.auto_odl.configure(state="disabled")
            self.workers_combo.configure(state="disabled")
            self.parallel_combo.configure(state="disabled")
            self.odl_cor.set(False)
            self.odl_save.set(False)

    def select_dir(self):
        """Select the automatic save directory."""
        dir_path = filedialog.askdirectory(
            initialdir="\\",
            title="Auto Save Location"
        )

        if dir_path:
            dir_path = dir_path.replace('/', '\\')
            self.auto_path.set(dir_path)

    def save_pref(self):
        """Save preferences and update the main application."""
        worker_text = self.odl_workers.get().strip()
        if worker_text.lower() == 'auto' or worker_text == '':
            worker_value = 0
        else:
            try:
                worker_value = int(worker_text)
                if worker_value < 1 or worker_value > 12:
                    raise ValueError
            except ValueError:
                messagebox.showerror(
                    "Invalid ODL workers",
                    "ODL Workers must be Auto or an integer from 1 to 12.",
                    parent=self.win,
                )
                return

        parallel_value = self.odl_parallel.get().strip().lower()
        if parallel_value not in {'auto', 'on', 'off'}:
            parallel_value = 'auto'

        self.menu_data['json'] = self.json_save.get()
        self.menu_data['pretty'] = self.json_pretty.get()
        self.menu_data['csv'] = self.csv_save.get()
        self.menu_data['html'] = self.html_save.get()
        self.menu_data['odl'] = self.odl.get()
        self.menu_data['odl_cor'] = self.odl_cor.get()
        self.menu_data['odl_save'] = self.odl_save.get()
        self.menu_data['odl_workers'] = worker_value
        self.menu_data['odl_parallel'] = parallel_value
        self.menu_data['path'] = self.auto_path.get()
        self.menu_data['hive'] = self.skip_hive.get()
        self.menu_data['legacy'] = self.legacy.get()

        self.update_main_menu()
        self.remove_odl_widgets()

        if not os.path.exists(self.menu_data['path']):
            os.makedirs(self.menu_data['path'])

        with open("ode.settings", "w") as jsonfile:
            json.dump(self.menu_data, jsonfile)

        self.win.destroy()

    def update_main_menu(self):
        """Update the File menu based on ODL preference."""
        if self.file_menu is None:
            return

        if self.menu_data['odl']:
            self.file_menu.entryconfig(
                "OneDrive logs",
                state='normal'
            )
        else:
            self.file_menu.entryconfig(
                "OneDrive logs",
                state='disabled'
            )

    def remove_odl_widgets(self):
        """Remove ODL widgets when ODL correlation is disabled."""
        if self.menu_data['odl_cor'] or self.info_frame is None:
            return

        for item in self.info_frame.winfo_children():
            if '.!notebook.!frame.' in str(item):
                item.destroy()

    def __callback(self):
        """Handle the window close button."""
        return

    def close_pref(self):
        """Close the preferences window without saving."""
        self.win.destroy()
