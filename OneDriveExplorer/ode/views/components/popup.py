import tkinter as tk
from dataclasses import dataclass

from PIL import Image, ImageTk


@dataclass(frozen=True)
class PopupTreeImages:
    root_drive: object
    deleted: object
    tenant_sync: object
    od_folder: object


class PopupManager:
    def __init__(
        self,
        root,
        tv,
        details,
        info_frame,
        application_path,
        images,
        remove_folder,
    ):
        self.root = root
        self.tv = tv
        self.details = details
        self.info_frame = info_frame
        self.images = images
        self.remove_folder = remove_folder

        self.rof_img = ImageTk.PhotoImage(
            Image.open(
                application_path + '/Images/popup/Icon11.ico'
            )
        )
        self.copy_img = ImageTk.PhotoImage(
            Image.open(
                application_path + '/Images/popup/copy.png'
            )
        )
        self.name_img = ImageTk.PhotoImage(
            Image.open(
                application_path + '/Images/popup/file_yellow_empty_new.png'
            )
        )
        self.path_img = ImageTk.PhotoImage(
            Image.open(
                application_path + '/Images/popup/file_yellow_open.png'
            )
        )
        self.details_img = ImageTk.PhotoImage(
            Image.open(
                application_path + '/Images/popup/language_window.png'
            )
        )
        self.exp_img = ImageTk.PhotoImage(
            Image.open(
                application_path + '/Images/popup/hierarchy1_expanded.png'
            )
        )
        self.col_img = ImageTk.PhotoImage(
            Image.open(
                application_path + '/Images/popup/hierarchy1.png'
            )
        )
        self.log_img = ImageTk.PhotoImage(
            Image.open(
                application_path + '/Images/popup/table_new.png'
            )
        )

    def do_popup(self, event):
        popup = None
        try:
            cur_item = event.widget.identify_row(event.y)
            event.widget.selection_set(cur_item)

            opened = event.widget.item(cur_item, 'open')
            values = event.widget.item(cur_item, 'values')
            image = event.widget.item(cur_item, 'image')

            popup = tk.Menu(self.root, tearoff=0)
            copy_menu = tk.Menu(self.root, tearoff=0)

            if image[0] == str(self.images.root_drive):
                popup.add_command(
                    label="Remove OneDrive Folder",
                    image=self.rof_img,
                    compound='left',
                    command=lambda: self.remove_folder(cur_item),
                )
                popup.add_separator()

            if image[0] != str(self.images.deleted):
                popup.add_cascade(
                    label="Copy",
                    image=self.copy_img,
                    compound='left',
                    menu=copy_menu,
                )

                if (
                    image[0] != str(self.images.tenant_sync)
                    and image[0] != str(self.images.od_folder)
                ):
                    copy_menu.add_command(
                        label="Name",
                        image=self.name_img,
                        compound='left',
                        command=lambda: self.copy_name(values),
                    )
                    copy_menu.add_command(
                        label="Path",
                        image=self.path_img,
                        compound='left',
                        command=lambda: self.copy_path(values),
                    )

                copy_menu.add_command(
                    label="Details",
                    image=self.details_img,
                    compound='left',
                    command=self.copy_details,
                )

            if image[0] == str(self.images.root_drive):
                popup.entryconfig("Copy", state='disable')
            elif image[0] != str(self.images.deleted):
                popup.entryconfig("Copy", state='normal')

            if event.widget is self.tv:
                if image[0] != str(self.images.deleted):
                    popup.add_separator()

                popup.add_command(
                    label="Expand folders",
                    image=self.exp_img,
                    compound='left',
                    command=lambda: self.open_children(cur_item),
                    accelerator="Alt+Down",
                )
                popup.add_command(
                    label="Collapse folders",
                    image=self.col_img,
                    compound='left',
                    command=lambda: self.close_children(cur_item),
                    accelerator="Alt+Up",
                )

                if opened:
                    popup.entryconfig(
                        "Collapse folders",
                        state='normal',
                    )
                else:
                    popup.entryconfig(
                        "Collapse folders",
                        state='disable',
                    )

            log_entry = self._get_log_entry()

            if log_entry:
                copy_menu.add_command(
                    label="Log Entries",
                    image=self.log_img,
                    compound='left',
                    command=log_entry.doExport,
                )

            popup.tk_popup(event.x_root, event.y_root)

        except IndexError:
            pass
        finally:
            if popup is not None:
                try:
                    popup.grab_release()
                except tk.TclError:
                    pass

    def _get_log_entry(self):
        for item in self.info_frame.winfo_children():
            if '.!notebook.!frame.!mytable' in str(item):
                return item
        return None

    def open_children(self, parent):
        self.tv.item(parent, open=True)

        for child in self.tv.get_children(parent):
            self.open_children(child)

    def close_children(self, parent):
        self.tv.item(parent, open=False)

        for child in self.tv.get_children(parent):
            self.close_children(child)

    def copy_details(self):
        self.root.clipboard_clear()
        self.root.clipboard_append(
            self.details.get("1.0", tk.END)
        )

    def copy_path(self, values):
        name_item = next(
            (value for value in values if 'name:' in value.lower()),
            None,
        )
        path_item = next(
            (value for value in values if 'path:' in value.lower()),
            None,
        )

        if name_item and path_item:
            name = name_item.split("Name: ")[1]
            path = path_item.split("Path: ")[1]
            line = f'{name}: {path}\\{name}'
        else:
            line = ''

        self.root.clipboard_clear()
        self.root.clipboard_append(line)

    def copy_name(self, values):
        name_item = next(
            (value for value in values if 'name:' in value.lower()),
            None,
        )

        if name_item:
            name = name_item.split("Name: ")[1]
        else:
            name = ''

        self.root.clipboard_clear()
        self.root.clipboard_append(name)
