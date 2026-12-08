"""Thumbnail table panel and image export actions."""

import io
import logging
import os
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import pandas as pd
from PIL import Image, ImageTk

from ode.views.dialogs.thumbnail_viewer import ThumbnailViewer

log = logging.getLogger(__name__)


class ThumbnailDataWindow(ttk.Frame):
    """Display thumbnail metadata and open full-size thumbnail previews."""

    PREVIEW_SIZE = (128, 128)

    def __init__(self, parent, df, ico, profile_name=None, progress_callback=None):
        super().__init__(parent)
        self.df = df
        self.ico = ico
        self.profile_name = profile_name
        self.progress_callback = progress_callback
        self._ode_tab_kind = "thumbnail"
        self.thumbnail_images = []
        self._row_lookup = {}
        self._df_to_item = {}

        self.configure_treeview_style()
        self.bind("<<ThemeChanged>>", self.configure_treeview_style)
        self.create_widgets()
        self.populate_tree()

    def configure_treeview_style(self, _event=None):
        ttk.Style().configure("Thumbnail.Treeview", rowheight=140)

    def create_widgets(self):
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)

        frame = ttk.Frame(self)
        frame.grid(row=0, column=0, sticky="nsew", padx=5, pady=5)
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(0, weight=1)

        tree_frame = ttk.Frame(frame, relief="groove", padding=5)
        tree_frame.grid(row=0, column=0, sticky="nsew", padx=5, pady=5)
        tree_frame.columnconfigure(0, weight=1)
        tree_frame.rowconfigure(0, weight=1)

        columns = [column for column in self.df.columns if column != "thumbnail"]
        self.tree = ttk.Treeview(
            tree_frame,
            columns=columns,
            show="tree headings",
            style="Thumbnail.Treeview",
        )
        self.tree.heading("#0", text="Thumbnail")
        self.tree.column("#0", width=150, minwidth=150, stretch=False, anchor="center")

        for column in columns:
            self.tree.heading(column, text=column, anchor="w")
            self.tree.column(column, width=150, minwidth=100, stretch=False, anchor="w")

        y_scroll = ttk.Scrollbar(tree_frame, orient="vertical", command=self.tree.yview)
        x_scroll = ttk.Scrollbar(tree_frame, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=y_scroll.set, xscrollcommand=x_scroll.set)

        self.tree.grid(row=0, column=0, sticky="nsew")
        y_scroll.grid(row=0, column=1, sticky="ns")
        x_scroll.grid(row=1, column=0, sticky="ew")

        ttk.Button(frame, text="Export All Images", command=self.export_all_images).grid(
            row=2, column=0, sticky="w", padx=5, pady=5
        )
        self.tree.bind("<Double-Button-1>", self.on_row_double_click)
        self.tree.bind("<Button-3>", self.on_row_right_click)
        self.tree.bind("<Button-2>", self.on_row_right_click)

    def populate_tree(self):
        self.tree.delete(*self.tree.get_children())
        self.thumbnail_images.clear()
        self._row_lookup.clear()
        self._df_to_item.clear()

        total = len(self.df)
        last_percent = -1
        for position, (df_index, row) in enumerate(self.df.iterrows(), start=1):
            photo = self._thumbnail_photo(row.get("thumbnail"))
            values = [self._display_value(row[column]) for column in self.df.columns if column != "thumbnail"]
            item_id = self.tree.insert("", "end", image=photo, values=values)
            self._row_lookup[item_id] = df_index
            self._df_to_item[df_index] = item_id

            if self.progress_callback is not None and total:
                percent = int(100.0 * position / total)
                if percent != last_percent:
                    last_percent = percent
                    self.progress_callback(total, position, "Rendering thumbnails. Please wait....")

    def _thumbnail_photo(self, thumbnail):
        if not isinstance(thumbnail, bytes):
            return None
        try:
            image = Image.open(io.BytesIO(thumbnail))
            image.thumbnail(self.PREVIEW_SIZE, Image.Resampling.LANCZOS)
            photo = ImageTk.PhotoImage(image)
            self.thumbnail_images.append(photo)
            return photo
        except Exception as exc:
            log.debug("Unable to decode thumbnail preview: %s", exc)
            return None

    @staticmethod
    def _display_value(value):
        if isinstance(value, bytes):
            return value.hex()
        try:
            if pd.isna(value):
                return ""
        except (TypeError, ValueError):
            pass
        return value


    def select_dataframe_row(self, df_index):
        """Select and reveal the thumbnail row represented by *df_index*."""
        item_id = self._df_to_item.get(df_index)
        if item_id is None:
            # CSV/project round-trips can change an integer index to its string
            # representation.  Compare textually before giving up.
            for candidate_index, candidate_item in self._df_to_item.items():
                if str(candidate_index) == str(df_index):
                    item_id = candidate_item
                    break
        if item_id is None or not self.tree.exists(item_id):
            return False

        self.tree.selection_set(item_id)
        self.tree.focus(item_id)
        self.tree.see(item_id)
        self.tree.focus_set()
        return True

    def on_row_double_click(self, event):
        item_id = self.tree.identify_row(event.y)
        df_index = self._row_lookup.get(item_id)
        if df_index is None:
            return

        thumbnail = self.df.loc[df_index].get("thumbnail")
        if not isinstance(thumbnail, bytes):
            return

        try:
            image = Image.open(io.BytesIO(thumbnail))
            self.show_image_popup(image, *image.size)
        except Exception as exc:
            log.warning("Unable to open thumbnail: %s", exc)

    def on_row_right_click(self, event):
        """Select the row under the pointer and show thumbnail actions."""
        region = self.tree.identify_region(event.x, event.y)
        if region not in {"tree", "cell"}:
            return "break"

        item_id = self.tree.identify_row(event.y)
        df_index = self._row_lookup.get(item_id)
        if df_index is None:
            return "break"

        self.tree.selection_set(item_id)
        self.tree.focus(item_id)
        self.tree.see(item_id)

        menu = tk.Menu(self.tree, tearoff=0)
        menu.add_command(label="Copy Row", command=lambda: self.copy_row(df_index))
        menu.add_command(label="Export Image...", command=lambda: self.export_image(df_index))
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            try:
                menu.grab_release()
            except tk.TclError:
                pass
        self._context_menu = menu
        return "break"

    def copy_row(self, df_index):
        """Copy the visible metadata for one thumbnail row as TSV."""
        if df_index not in self.df.index:
            return False

        columns = [column for column in self.df.columns if column != "thumbnail"]
        row = self.df.loc[df_index]
        header = "\t".join(str(column) for column in columns)
        values = "\t".join(str(self._display_value(row[column])) for column in columns)
        self.clipboard_clear()
        self.clipboard_append(f"{header}\n{values}")
        return True

    def export_image(self, df_index):
        """Export the original image bytes for one thumbnail row."""
        if df_index not in self.df.index:
            return False

        row = self.df.loc[df_index]
        thumbnail = row.get("thumbnail")
        if not isinstance(thumbnail, bytes):
            messagebox.showwarning(
                "Export Image",
                "The selected row does not contain image data.",
                parent=self,
            )
            return False

        extension, format_name = self._image_extension(thumbnail)
        drive_item_id = row.get("driveItemId")
        if self._display_value(drive_item_id) == "":
            drive_item_id = row.get("listItemUniqueId")
        if self._display_value(drive_item_id) == "":
            drive_item_id = df_index

        file_id = self._safe_filename(f"thumbnail_{df_index}_{drive_item_id}")
        target = filedialog.asksaveasfilename(
            parent=self,
            title="Export Thumbnail Image",
            initialfile=f"{file_id}.{extension}",
            defaultextension=f".{extension}",
            filetypes=[(f"{format_name} image", f"*.{extension}"), ("All files", "*.*")],
        )
        if not target:
            return False

        try:
            with open(target, "wb") as handle:
                handle.write(thumbnail)
        except OSError as exc:
            log.error("Unable to export thumbnail %s: %s", df_index, exc)
            messagebox.showerror(
                "Export Image",
                f"Unable to export the selected image.\n\n{exc}",
                parent=self,
            )
            return False
        return True

    @staticmethod
    def _image_extension(thumbnail):
        """Return a practical extension and format label for image bytes."""
        try:
            with Image.open(io.BytesIO(thumbnail)) as image:
                format_name = (image.format or "PNG").upper()
        except Exception:
            return "png", "PNG"

        extensions = {
            "JPEG": "jpg",
            "JPG": "jpg",
            "TIFF": "tif",
            "ICO": "ico",
        }
        return extensions.get(format_name, format_name.lower()), format_name

    def show_image_popup(self, image, width=None, height=None):
        """Compatibility entry point; dimensions are read from the PIL image."""
        ThumbnailViewer(self, image, self.ico)

    def export_all_images(self):
        folder = filedialog.askdirectory(parent=self, title="Select Export Folder")
        if not folder:
            return

        exported = 0
        failed = 0
        for index, row in self.df.iterrows():
            thumbnail = row.get("thumbnail")
            if not isinstance(thumbnail, bytes):
                failed += 1
                continue

            try:
                image = Image.open(io.BytesIO(thumbnail))
                drive_item_id = row.get("driveItemId")
                file_id = self._safe_filename(f"thumbnail_{index}_{drive_item_id}")
                extension = (image.format or "png").lower()
                image.save(os.path.join(folder, f"{file_id}.{extension}"))
                exported += 1
            except Exception as exc:
                log.error("Unable to export thumbnail %s: %s", index, exc)
                failed += 1

        messagebox.showinfo(
            "Export Complete",
            f"Exported: {exported}\nFailed: {failed}",
            parent=self,
        )

    @staticmethod
    def _safe_filename(value):
        for char in '<>:"/\\|?*':
            value = value.replace(char, "_")
        return value
