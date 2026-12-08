"""Image models and composition helpers used by tree result rendering."""

import hashlib
from dataclasses import dataclass
from io import BytesIO
from PIL import Image, ImageTk

@dataclass(frozen=True)
class ResultImages:
    hdd_big: object
    cloud_big: object
    cloud_p_big: object
    building_big: object
    directory_big: object
    vault_big: object
    vault_open_big: object
    link_big: object

    file_del_big: object
    file_yellow_big: object

    available_big: object
    excluded_big: object
    online_not_sync_big: object
    online_not_link_big: object
    online_big: object
    sync_big: object
    not_sync_big: object
    not_link_big: object
    unknown_big: object

    always_available_big: object
    available_offline_big: object
    shared_big: object
    locked_big: object

    f_1_big: object
    f_2_big: object
    f_3_big: object
    f_4_big: object
    f_5_big: object
    f_6_big: object
    f_7_big: object
    f_8_big: object
    f_9_big: object
    f_10_big: object
    f_11_big: object
    f_12_big: object
    f_13_big: object
    f_14_big: object
    f_15_big: object

    od_folder: object
    od_p_folder: object
    tenant_sync: object

class CreateImage:
    def __init__(self, status, image_type=None, small=False, image_cache=None):
        self.status = status
        self.image_type = image_type
        self.small = small
        self.image_cache = image_cache
        self.output_image = None
        self.sha1 = hashlib.sha1()

        self.create_output_image()
        self.sha1_digest = self.update_image_dictionary()

    def create_output_image(self):
        if self.image_type:
            total_width = 84
        elif self.small:
            total_width = 16
        else:
            total_width = sum(
                image.width for image in self.status
            ) + (33 if self.image_type else 0)

        output_height = 32 if self.image_type else 16

        self.output_image = Image.new(
            "RGBA",
            (total_width, output_height),
            (0, 0, 0, 0),
        )

        width = 0

        if self.image_type:
            for image in self.image_type:
                self.output_image.paste(image, (0, 0), image)
            width = 33

        for image in self.status:
            if self.small:
                self.output_image.paste(image, (0, 0), image)
            else:
                self.output_image.paste(image, (width, 0))
                width += image.width

    def update_image_dictionary(self):
        fp = BytesIO()
        self.output_image.save(fp, "png")
        fp.seek(0)

        self.sha1.update(fp.read())
        digest = self.sha1.hexdigest()

        if digest not in self.image_cache:
            fp.seek(0)
            image = ImageTk.PhotoImage(Image.open(fp))
            self.image_cache[digest] = image

        return digest
