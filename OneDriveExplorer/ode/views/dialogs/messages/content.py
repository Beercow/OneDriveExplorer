"""MessageContent behavior for the messages dialog."""

import re

import tkinter as tk
class MessageContentMixin:
    def clear(self):
        self.tb.config(state="normal")
        self.tb.delete("1.0", tk.END)
        self.tb.config(state="disabled")

        self.log_capture_string.truncate(0)
        self.log_capture_string.seek(0)

        self.tree.delete(*self.tree.get_children())

        mcount = len(
            self.log_capture_string.getvalue().split("\n")
        ) - 1

        self.total["text"] = f"Total messages: {mcount}"

        self.message["text"] = mcount
        self.message["background"] = ""
        self.message["foreground"] = ""

    def restore_tree_messages(self):
        self.tree.delete(*self.tree.get_children())

        data = self.log_capture_string.getvalue().split("\n")

        for item in data:
            item = item.replace("\x00", "").split(", ", 2)

            try:
                image = self.message_images.get(
                    item[1],
                    "",
                )
            except IndexError:
                image = ""

            try:
                self.tree.insert(
                    "",
                    "end",
                    values=item,
                    image=image,
                )
            except Exception:
                break

        mcount = len(
            self.log_capture_string.getvalue().split("\n")
        ) - 1

        self.total["text"] = f"Total messages: {mcount}"
        self.message["text"] = mcount

    def select(self, event=None):
        self.tb.config(state="normal")
        self.tb.delete("1.0", tk.END)

        current_item = self.tree.selection()

        if not current_item:
            self.tb.config(state="disabled")
            return

        values = self.tree.item(
            current_item[0],
            "values",
        )

        try:
            self.tb.insert(
                tk.END,
                re.sub(
                    "(.{87})",
                    "\\1\n",
                    values[2],
                    0,
                    re.DOTALL,
                ),
            )
        except IndexError:
            pass

        self.tb.config(state="disabled")
