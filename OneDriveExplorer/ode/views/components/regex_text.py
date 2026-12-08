"""Reusable Tk Text widget with regex highlighting support."""

import tkinter as tk


class CustomText(tk.Text):
    """Tkinter Text widget with regular-expression highlighting."""

    def highlight_pattern(
        self,
        pattern,
        tag,
        start="1.0",
        end="end",
        regexp=False,
    ):
        start = self.index(start)
        end = self.index(end)

        self.mark_set("matchStart", start)
        self.mark_set("matchEnd", start)
        self.mark_set("searchLimit", end)

        count = tk.IntVar()

        while True:
            index = self.search(
                pattern,
                "matchEnd",
                "searchLimit",
                count=count,
                regexp=regexp,
            )

            if index == "":
                break

            if count.get() == 0:
                break

            self.mark_set("matchStart", index)
            self.mark_set(
                "matchEnd",
                f"{index}+{count.get()}c",
            )

            self.tag_add(
                tag,
                "matchStart",
                "matchEnd",
            )
