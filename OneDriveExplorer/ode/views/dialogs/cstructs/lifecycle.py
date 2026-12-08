"""CStructLifecycle behavior for the CStruct browser."""


class CStructLifecycleMixin:
    def close_plugins(self):
        self.root.unbind("<Configure>")
        self.win.unbind("<Configure>")
        self.win.destroy()

    def sync_windows(self, window, event=None):
        x = self.root.winfo_x()
        y = self.root.winfo_y()

        self.win.geometry(
            "+%d+%d" % (x, y)
        )
