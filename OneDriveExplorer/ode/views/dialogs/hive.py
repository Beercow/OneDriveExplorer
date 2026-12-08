import tkinter as tk
from tkinter import filedialog, ttk


class Hive:
    def __init__(self, root, application_path, reg_img, trash_img, sql=False):
        self.root = root
        self.application_path = application_path
        self.reg_img = reg_img
        self.trash_img = trash_img
        self.sql = sql
        
        self.reghive = None
        self.recbin = None

        self.create_window()
        self.create_widgets()
        self.sync_windows()

        self.root.bind("<Configure>", self.sync_windows)
        self.win.bind("<Configure>", self.sync_windows)

    def create_window(self):
        self.win = tk.Toplevel(self.root)
        self.win.wm_transient(self.root)
        self.win.title("Load User Hive - NTUSER.DAT")
        self.win.iconbitmap(
            self.application_path + "/Images/titles/question.ico"
        )
        self.win.grab_set()
        self.win.focus_force()
        self.win.resizable(False, False)
        self.win.protocol("WM_DELETE_WINDOW", self.close_hive)

    def create_widgets(self):
        self.frame = ttk.Frame(self.win)

        self.inner_frame = ttk.Frame(
            self.frame,
            relief="groove",
            padding=5
        )

        self.button_frame = ttk.Frame(self.inner_frame)

        self.frame.grid(row=0, column=0)
        self.inner_frame.grid(
            row=0,
            column=0,
            padx=5,
            pady=5
        )
        self.button_frame.grid(
            row=2,
            column=0,
            columnspan=3
        )

        self.label_i = ttk.Label(
            self.inner_frame,
            image=self.reg_img
        )

        self.label = ttk.Label(
            self.inner_frame,
            text=(
                "User's registry hive (NTUSER.DAT) allows the mount "
                "points of the SyncEngines to be resolved.\n\n"
                "Do you want to provide a registry hive?\n"
            )
        )

        self.label_l = ttk.Label(
            self.inner_frame,
            text="Note:"
        )

        self.label_r = ttk.Label(
            self.inner_frame,
            text=(
                "To bypass this dialog and skip loading hive, hold "
                "SHIFT when loading <UserCid>.dat\n"
                "This dialog can also be bypassed in the Preferences "
                "settings.\n"
            )
        )

        self.yes = ttk.Button(
            self.button_frame,
            text="Yes",
            takefocus=False,
            command=self.get_hive
        )

        self.no = ttk.Button(
            self.button_frame,
            text="No",
            takefocus=False,
            command=self.close_hive
        )

        self.label_i.grid(
            row=0,
            column=0,
            rowspan=2,
            padx=(0, 5),
            sticky="n"
        )

        self.label.grid(
            row=0,
            column=1,
            columnspan=2,
            pady=(5, 0),
            sticky="w"
        )

        self.label_l.grid(
            row=1,
            column=1,
            sticky="nw"
        )

        self.label_r.grid(
            row=1,
            column=2,
            padx=5,
            sticky="w"
        )

        self.yes.grid(
            row=0,
            column=0,
            padx=(0, 5),
            pady=5,
            sticky="e"
        )

        self.no.grid(
            row=0,
            column=1,
            pady=5,
            sticky="w"
        )

    def close_hive(self):
        self.win.destroy()

    def get_hive(self):
        self.reghive = filedialog.askopenfilename(
            initialdir="/",
            title="Open User Registry Hive",
            filetypes=(("NTUSER.DAT", "*.dat"),)
        )

        if self.reghive:
            self.win.destroy()

            if not self.sql:
                dialog = RecycleBin(
                    self.root,
                    self.application_path,
                    self.trash_img
                )
                self.root.wait_window(dialog.win)
                self.recbin = dialog.recbin

    def sync_windows(self, event=None):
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


class RecycleBin:
    def __init__(self, root, application_path, trash_img):
        self.root = root
        self.application_path = application_path
        self.trash_img = trash_img
        self.recbin = None

        self.create_window()
        self.create_widgets()
        self.sync_windows()

        self.root.bind("<Configure>", self.sync_windows)
        self.win.bind("<Configure>", self.sync_windows)

    def create_window(self):
        self.win = tk.Toplevel(self.root)
        self.win.wm_transient(self.root)
        self.win.title("$Recycle.Bin")
        self.win.iconbitmap(
            self.application_path + "/Images/titles/trashcan.ico"
        )
        self.win.grab_set()
        self.win.focus_force()
        self.win.resizable(False, False)
        self.win.protocol(
            "WM_DELETE_WINDOW",
            self.close_rec_bin
        )

    def create_widgets(self):
        self.frame = ttk.Frame(self.win)

        self.inner_frame = ttk.Frame(
            self.frame,
            relief="groove",
            padding=5
        )

        self.button_frame = ttk.Frame(self.inner_frame)

        self.frame.grid(row=0, column=0)
        self.inner_frame.grid(
            row=0,
            column=0,
            padx=5,
            pady=5
        )
        self.button_frame.grid(
            row=2,
            column=0,
            columnspan=3
        )

        self.label_i = ttk.Label(
            self.inner_frame,
            image=self.trash_img
        )

        self.label = ttk.Label(
            self.inner_frame,
            text=(
                "Providing the path to $Recycle.Bin allows retrieval "
                "of deleted files.\n\n"
                "Do you want to provide the location of "
                "$Recycle.Bin?\n"
            )
        )

        self.yes = ttk.Button(
            self.button_frame,
            text="Yes",
            takefocus=False,
            command=self.get_rec_bin
        )

        self.no = ttk.Button(
            self.button_frame,
            text="No",
            takefocus=False,
            command=self.close_rec_bin
        )

        self.label_i.grid(
            row=0,
            column=0,
            rowspan=2,
            sticky="n"
        )

        self.label.grid(
            row=0,
            column=1,
            columnspan=2,
            pady=(5, 0),
            sticky="w"
        )

        self.yes.grid(
            row=0,
            column=0,
            padx=(0, 5),
            pady=5,
            sticky="e"
        )

        self.no.grid(
            row=0,
            column=1,
            pady=5,
            sticky="w"
        )

    def close_rec_bin(self):
        self.win.destroy()

    def get_rec_bin(self):
        self.recbin = filedialog.askdirectory(
            initialdir="/",
            title="Open"
        )

        if self.recbin:
            self.win.destroy()

    def sync_windows(self, event=None):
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
