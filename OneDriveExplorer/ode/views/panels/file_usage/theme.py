"""FileUsageTheme behavior for the File Usage panel."""

from tkinter import ttk
class FileUsageThemeMixin:
    def update_theme_colors(self, event=None):
        self.style = ttk.Style()
        self.bg = self.style.lookup('TFrame', 'background')
        self.fg = self.style.lookup('TFrame', 'foreground') or "black"
        self.email_header.update_textbox_theme(self.bg, self.fg)
        self.paned_window.config(background=self.bg, sashwidth=6)
        self.sp_header.config(background=self.bg, sashwidth=6)
        self.sp_header.tree_frame.config(background=self.bg)
        self.sp_header.o_file_treeview._apply_treeview_style()
        self.style.configure('Email.Treeview', rowheight=40)
        self.file_treeview._apply_treeview_style()

        self._apply_label_theme(self)

    def _apply_label_theme(self, widget):
        for child in widget.winfo_children():
            if isinstance(child, ttk.Label):
                bg = child.cget('background')
                if str(bg) == '#eff0f1':
                    child.configure(background='', foreground='')
            else:
                self._apply_label_theme(child)
