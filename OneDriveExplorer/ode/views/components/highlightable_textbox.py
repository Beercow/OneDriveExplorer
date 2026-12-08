"""Highlightable text label for the details pane."""

from tkinter import ttk


class HighlightableTextBox:
    NORMAL_STYLE = "Metadata.TLabel"
    HOVER_STYLE = "MetadataHover.TLabel"

    def __init__(
        self,
        master,
        text,
        font,
        wraplength=None,
        *,
        style,
        selection_background_provider,
        clipboard_root,
    ):
        self.style = style
        self.selection_background_provider = selection_background_provider
        self.clipboard_root = clipboard_root
        self.highlighted = False
        self._hovered = False
        self.label = ttk.Label(
            master,
            text=text,
            font=font,
            style=self.NORMAL_STYLE,
            wraplength=wraplength,
        )
        self.label.bind("<Enter>", self.on_enter)
        self.label.bind("<Leave>", self.on_leave)
        self.label.bind("<Button-3>", lambda event: self.copy_text())

    def _apply_style(self):
        active = self.highlighted or self._hovered
        self.label.configure(style=self.HOVER_STYLE if active else self.NORMAL_STYLE)

    def on_enter(self, event=None):
        self._hovered = True
        self._apply_style()

    def on_leave(self, event=None):
        self._hovered = False
        self._apply_style()

    def update_theme(self):
        """Re-apply the appropriate shared style after a skin change."""
        self._apply_style()

    def clear_highlight(self):
        self.highlighted = False
        self._apply_style()

    def copy_text(self):
        selected_text = self.label["text"]
        self.clipboard_root.clipboard_clear()
        self.clipboard_root.clipboard_append(selected_text)
