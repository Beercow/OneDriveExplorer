"""MessageLifecycle behavior for the messages dialog."""

class MessageLifecycleMixin:
    def sync_windows(self, event=None):
        x = self.root.winfo_x()
        y = self.root.winfo_y()

        self.win.geometry(
            f"+{x}+{y}"
        )

    def close_mess(self):
        self.root.unbind("<Configure>")
        self.win.unbind("<Configure>")
        self.win.destroy()

    def onmotion(self):
        self.update()
