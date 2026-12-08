"""Tree item renderer for parsed OneDrive records."""

import ast
import hashlib

from .images import CreateImage

class Result:
    def __init__(
        self,
        master,
        *args,
        folder=True,
        folder_shared="",
        tags="",
        images=None,
        image_cache=None,
        insert_callback=None,
    ):
        self.master = master
        self.args = args
        self.folder = folder
        self.folder_shared = folder_shared
        self.tags = tags
        self.images = images
        self.image_cache = image_cache
        self.insert_callback = insert_callback

        self.type = []
        self.status = []
        self.sha1 = hashlib.sha1()

        self.lock_list = [
            "AddListItems",
            "EditListItems",
            "DeleteListItems",
            "DeleteVersions",
            "ManageLists",
        ]

        self.process_args()

    def process_args(self):
        values_list = list(self.args[0])
        text = ""
        image_key = self.args[2]

        if image_key == str(self.images.hdd_big):
            text = f"  {self.args[0][1]}\n  {self.args[0][2]}"
            self.type.append(self.images.hdd_big)
            self.folder = False

        elif image_key in (
            str(self.images.od_folder),
            str(self.images.od_p_folder),
            str(self.images.tenant_sync),
        ):
            spo_permissions = next(
                (
                    ast.literal_eval(
                        item.split("spoPermissions: ", 1)[1]
                    )
                    for item in self.args[0]
                    if item.startswith("spoPermissions: ")
                ),
                "",
            )

            perm_mask = next(
                (
                    item.split("PermMask: ", 1)[1]
                    for item in self.args[0]
                    if item.startswith("PermMask: ")
                ),
                "",
            )

            if "+" in self.args[0][2]:
                self.type.append(self.images.building_big)
            elif image_key == str(self.images.od_p_folder):
                self.type.append(self.images.cloud_p_big)
            else:
                self.type.append(self.images.cloud_big)

            if (
                not set(self.lock_list).intersection(spo_permissions)
                or perm_mask == "Read"
            ) and "!" not in self.args[0][2]:
                self.status.append(self.images.locked_big)

            scope_item = next(
                (
                    value
                    for value in self.args[0]
                    if "scopeid:" in value.lower()
                ),
                None,
            )
            remote_path_item = next(
                (
                    value
                    for value in self.args[0]
                    if "remotepath:" in value.lower()
                ),
                None,
            )

            text = f"  {scope_item}\n  {remote_path_item}"

        else:
            name_item = next(
                (
                    value
                    for value in self.args[0]
                    if "name:" in value.lower()
                ),
                None,
            )
            path_item = next(
                (
                    value
                    for value in self.args[0]
                    if "path:" in value.lower()
                ),
                None,
            )

            text = f"  {name_item}\n  {path_item}"
            self.process_folder_status(values_list)

        values = tuple(values_list)

        image_creator = CreateImage(
            self.status,
            self.type,
            image_cache=self.image_cache,
        )

        self.insert_into_treeview(
            self.args[1],
            image_creator.sha1_digest,
            text,
            values,
        )

    def process_folder_status(self, values_list):
        if self.folder:
            folder_color = next(
                (
                    item.split(" ")[1]
                    for item in self.args[0]
                    if (
                        "foldercolor:" in item.lower()
                        and len(item.split(" ")) > 1
                    )
                ),
                0,
            )

            pin_state = next(
                (
                    item.split(" ")[1]
                    for item in self.args[0]
                    if (
                        item.lower().startswith("pinstate:")
                        and len(item.split(" ")) > 1
                    )
                ),
                None,
            )

            if int(folder_color) in range(1, 16):
                self.type.append(
                    self.get_folder_color(folder_color)
                )
            else:
                self.type.append(self.images.directory_big)

            if pin_state:
                self.status.append(
                    self.get_pin_state(pin_state)
                )

            for num in ["5", "7", "9", "10", "11", "12", ""]:
                if any(
                    "folderstatus:" in item.lower() and num in item
                    for item in self.args[0]
                ):
                    self.handle_folder_status(num, values_list)

        else:
            self.process_non_folder_status(values_list)

    def handle_folder_status(self, num, values_list):
        spo_permissions = next(
            (
                ast.literal_eval(
                    item.split("spoPermissions: ", 1)[1]
                )
                for item in self.args[0]
                if item.startswith("spoPermissions: ")
            ),
            "",
        )

        perm_mask = next(
            (
                item.split("PermMask: ", 1)[1]
                for item in self.args[0]
                if item.startswith("PermMask: ")
            ),
            "",
        )

        if num == "":
            pass
        elif num == "7" and len(values_list) > 13:
            shortcut_item = next(
                (
                    item
                    for item in self.args[0]
                    if "shortcutitemindex:" in item.lower()
                ),
                None,
            )

            if shortcut_item and int(shortcut_item.split(" ")[1]) > 0:
                self.type.clear()

                self.type.append(
                    self.images.vault_big
                    if any(
                        item == "itemIndex: 0"
                        for item in self.args[0]
                    )
                    else self.images.vault_open_big
                )
            else:
                self.type.append(self.images.link_big)

        elif num == "7":
            pass

        elif num == "5":
            self.status.append(
                self.get_status_image(num)
            )

        else:
            self.type.append(
                self.get_type_image(num)
            )

        shared_item = next(
            (
                item.split(" ")[1]
                for item in self.args[0]
                if (
                    "shareditem:" in item.lower()
                    and len(item.split(" ")) > 1
                )
            ),
            "",
        )

        if shared_item == "1":
            self.status.append(self.images.shared_big)

        if (
            not set(self.lock_list).intersection(spo_permissions)
            or perm_mask == "Read"
        ):
            if len(spo_permissions) > 0 or perm_mask == "Read":
                self.status.append(self.images.locked_big)

    def process_non_folder_status(self, values_list):
        if len(values_list) != 3:
            if self.tags == "red":
                self.type.append(self.images.file_del_big)
            else:
                self.type.append(self.images.file_yellow_big)

            values_list[0] = (
                f"  Date modified: {self.args[0][0]}\n"
                f"  Size: {self.args[0][1]}"
            )

            spo_permissions = next(
                (
                    ast.literal_eval(
                        item.split("spoPermissions: ", 1)[1]
                    )
                    for item in self.args[0]
                    if item.startswith("spoPermissions: ")
                ),
                "",
            )

            perm_mask = next(
                (
                    item.split("PermMask: ", 1)[1]
                    for item in self.args[0]
                    if item.startswith("PermMask: ")
                ),
                "",
            )

            shared_item = next(
                (
                    item.split(" ")[1]
                    for item in self.args[0]
                    if (
                        item.lower().startswith("shareditem:")
                        and len(item.split(" ")) > 1
                    )
                ),
                "",
            )

            hydration_type = next(
                (
                    item.split(" ")[1]
                    for item in self.args[0]
                    if (
                        item.lower().startswith("lasthydrationtype:")
                        and len(item.split(" ")) > 1
                    )
                ),
                "",
            )

            last_known_pin_state = next(
                (
                    item.split(" ")[1]
                    for item in self.args[0]
                    if (
                        item.lower().startswith("lastknownpinstate:")
                        and len(item.split(" ")) > 1
                    )
                ),
                "",
            )

            pin_state = next(
                (
                    item.split(" ")[1]
                    for item in self.args[0]
                    if (
                        item.lower().startswith("pinstate:")
                        and len(item.split(" ", 1)) > 1
                    )
                ),
                None,
            )

            for num in ["2", "5", "6", "7", "8"]:
                if any(
                    (
                        item.lower().startswith("filestatus:")
                        or item.lower().startswith("inrecyclebin:")
                    )
                    and num in item
                    for item in self.args[0]
                ):
                    if last_known_pin_state in ["0", "1"] and num == "2":
                        self.status.append(
                            self.get_ln_pin_state(
                                last_known_pin_state
                            )
                        )
                    elif (
                        hydration_type.lower() == "passive"
                        and num == "2"
                    ):
                        self.status.append(
                            self.images.always_available_big
                        )
                    elif num in ("6", "7"):
                        self.type.append(
                            self.get_type_image(num)
                        )
                        self.status.append(
                            self.get_status_image(num)
                        )
                    else:
                        self.status.append(
                            self.get_status_image(num)
                        )

            if pin_state:
                self.status.append(
                    self.get_pin_state(pin_state)
                )

            if shared_item == "1" or self.folder_shared == "1":
                self.status.append(self.images.shared_big)

            if (
                (
                    not set(self.lock_list).intersection(
                        spo_permissions
                    )
                    and not any(
                        item.lower().startswith("inrecyclebin:")
                        for item in self.args[0]
                    )
                )
                or perm_mask == "Read"
            ):
                if len(spo_permissions) > 0 or perm_mask == "Read":
                    self.status.append(self.images.locked_big)

    def get_folder_color(self, num):
        folder_colors = {
            "1": self.images.f_1_big,
            "2": self.images.f_2_big,
            "3": self.images.f_3_big,
            "4": self.images.f_4_big,
            "5": self.images.f_5_big,
            "6": self.images.f_6_big,
            "7": self.images.f_7_big,
            "8": self.images.f_8_big,
            "9": self.images.f_9_big,
            "10": self.images.f_10_big,
            "11": self.images.f_11_big,
            "12": self.images.f_12_big,
            "13": self.images.f_13_big,
            "14": self.images.f_14_big,
            "15": self.images.f_15_big,
        }

        return folder_colors[num]

    def get_type_image(self, num):
        type_images = {
            "6": self.images.not_sync_big,
            "7": self.images.not_link_big,
            "9": self.images.sync_big,
            "10": self.images.not_sync_big,
            "11": self.images.not_link_big,
            "12": self.images.unknown_big,
        }

        return type_images[num]

    def get_status_image(self, num):
        status_images = {
            "2": self.images.available_big,
            "5": self.images.excluded_big,
            "6": self.images.online_not_sync_big,
            "7": self.images.online_not_link_big,
            "8": self.images.online_big,
            "9": self.images.sync_big,
            "10": self.images.not_sync_big,
            "11": self.images.not_link_big,
        }

        return status_images[num]

    def get_ln_pin_state(self, num):
        return {
            "0": self.images.available_big,
            "1": self.images.always_available_big,
        }[num]

    def get_pin_state(self, num):
        return {
            "0": self.images.online_big,
            "1": self.images.available_offline_big,
            "2": self.images.online_big,
        }[num]

    def insert_into_treeview(self, iid, image_sha1, text, values):
        self.insert_callback(
            iid,
            self.image_cache[image_sha1],
            text,
            values,
            self.tags,
        )
