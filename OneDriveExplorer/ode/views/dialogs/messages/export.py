"""MessageExport behavior for the messages dialog."""

import logging
from datetime import datetime

import numpy as np
import pandas as pd
from tkinter import filedialog

from ..message_export_result import ExportResult
class MessageExportMixin:
    def export_message(self, event=None):
        path = filedialog.askdirectory(initialdir="/")

        if not path:
            return

        self.disable_export_buttons()

        self.value_label["text"] = (
            "Exporting messages. Please wait..."
        )

        self.pb.start()
        self.show_export_status()

        excel_name = self.generate_excel_name(path)

        try:
            with pd.ExcelWriter(excel_name) as writer:
                self.write_dataframe_to_excel(writer)

            self.pb.stop()

            ExportResult(
                self.win,
                excel_name,
                self.application_path,
                info_img=self.info_img,
                error_img=self.error_img,
            )

        except Exception as e:
            logging.error(e)

            ExportResult(
                self.win,
                e,
                self.application_path,
                failed=True,
                info_img=self.info_img,
                error_img=self.error_img,
            )

            self.restore_tree_messages()

        self.hide_export_status()
        self.enable_export_buttons()

    def disable_export_buttons(self):
        self.clear.config(state="disabled")
        self.export.config(state="disabled")

    def enable_export_buttons(self):
        self.clear.config(state="normal")
        self.export.config(state="normal")

    def show_export_status(self):
        self.value_label.grid(
            row=2,
            column=1,
            pady=(0, 5),
        )

        self.pb.grid(
            row=2,
            column=2,
            pady=(0, 5),
        )

    def hide_export_status(self):
        self.value_label.grid_forget()
        self.pb.grid_forget()

    def generate_excel_name(self, path):
        return (
            path
            + "\\OneDriveExplorerMessages_"
            + datetime.now().strftime("%Y-%m-%dT%H%M%S.xlsx")
        )

    def write_dataframe_to_excel(self, writer):
        ids = self.tree.get_children()
        records = []

        for item_id in ids:
            records.append(
                self.tree.item(
                    item_id,
                    "values",
                )
            )

        df = pd.DataFrame.from_records(
            records,
            columns=[
                "Message Date",
                "Message Type",
                "Message",
            ],
        )

        row_count = len(df.index)

        if row_count > 1048576:
            groups = df.groupby(
                np.arange(len(df.index)) // 1048575
            )

            for frame_no, frame in groups:
                frame.to_excel(
                    writer,
                    f"OneDriveExplorer Messages {frame_no}",
                    index=False,
                )
        else:
            df.to_excel(
                writer,
                "OneDriveExplorer Messages",
                index=False,
            )
