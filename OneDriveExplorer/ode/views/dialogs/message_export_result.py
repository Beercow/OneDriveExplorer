"""Result dialog shown after exporting the message log."""

import tkinter as tk
from tkinter import ttk


class ExportResult:
    """Display the result of a message export."""

    def __init__(
        self,
        root,
        excel_name,
        application_path,
        failed=False,
        info_img=None,
        error_img=None,
    ):
        self.root = root
        self.application_path = application_path
        self.failed = failed
        self.info_img = info_img
        self.error_img = error_img

        self.excel_name = (
            excel_name.replace("/", "\\")
            if not failed
            else excel_name
        )

        self.create_result_window()

    def create_result_window(self):
        title = (
            "Export failed!"
            if self.failed
            else "Export successful!"
        )

        self.win = tk.Toplevel(self.root)
        self.win.wm_transient(self.root)
        self.win.title(title)
        self.win.iconbitmap(
            self.application_path
            + "/Images/titles/OneDrive.ico"
        )
        self.win.grab_set()
        self.win.focus_force()
        self.win.resizable(False, False)

        self.frame = ttk.Frame(self.win)

        self.inner_frame = ttk.Frame(
            self.frame,
            relief="groove",
            padding=5,
        )

        self.configure_grid_weights()
        self.configure_frames()
        self.create_widgets()

        self.sync_windows()

        self.root.bind(
            "<Configure>",
            self.sync_windows,
        )

        self.win.bind(
            "<Configure>",
            self.sync_windows,
        )

    def configure_grid_weights(self):
        for widget in (
            self.win,
            self.frame,
            self.inner_frame,
        ):
            widget.grid_rowconfigure(
                0,
                weight=1,
            )

            widget.grid_columnconfigure(
                0,
                weight=1,
            )

    def configure_frames(self):
        self.frame.grid(
            row=0,
            column=0,
        )

        self.inner_frame.grid(
            row=0,
            column=0,
            padx=5,
            pady=5,
        )

    def create_widgets(self):
        info_image = (
            self.error_img
            if self.failed
            else self.info_img
        )

        label_text = (
            f"Messages "
            f'{"failed to" if self.failed else "exported to"}:'
            f"\n\n{self.excel_name}"
        )

        self.label_i = ttk.Label(
            self.inner_frame,
            image=info_image,
        )

        self.label = ttk.Label(
            self.inner_frame,
            text=label_text,
        )

        self.btn = ttk.Button(
            self.inner_frame,
            text="OK",
            takefocus=False,
            command=self.ok,
        )

        self.label_i.grid(
            row=0,
            column=0,
        )

        self.label.grid(
            row=0,
            column=1,
            padx=(0, 5),
        )

        self.btn.grid(
            row=1,
            column=0,
            columnspan=2,
            pady=5,
        )

    def ok(self):
        self.root.unbind("<Configure>")
        self.win.destroy()

    def sync_windows(self, event=None):
        x = self.root.winfo_x()
        y = self.root.winfo_y()
        w = self.root.winfo_width()
        h = self.root.winfo_height()

        try:
            self.win.geometry(
                "+%d+%d" % (
                    x + w / 2,
                    y + h / 2,
                )
            )
        except Exception:
            pass
