"""Interactive thumbnail viewer with zooming and panning."""

import tkinter as tk
from tkinter import ttk

from PIL import Image, ImageTk


class ThumbnailViewer(tk.Toplevel):
    """Display a PIL image in a reusable zoom/pan window."""

    MIN_ZOOM = 0.1
    ZOOM_STEP = 1.25

    def __init__(self, parent, image, icon_path=None):
        super().__init__(parent)
        self.original_image = image.copy()
        self.zoom = 1.0
        self.image_id = None
        self.photo = None

        width, height = self.original_image.size
        self.title(f"Thumbnail - {width}x{height}")
        if icon_path:
            try:
                self.iconbitmap(icon_path)
            except tk.TclError:
                pass
        self.geometry("800x600")

        self._build_widgets()
        self._bind_events()
        self._update_canvas_theme()
        self._update_image()
        self.focus_set()

    def _build_widgets(self):
        outer = ttk.Frame(self)
        outer.pack(fill="both", expand=True)

        main = ttk.Frame(outer, relief="groove", padding=5)
        main.pack(fill="both", expand=True, padx=5, pady=5)
        main.columnconfigure(0, weight=1)
        main.rowconfigure(0, weight=1)

        image_border = ttk.Frame(main, relief="groove", padding=3)
        image_border.grid(row=0, column=0, sticky="nsew")
        image_border.columnconfigure(0, weight=1)
        image_border.rowconfigure(0, weight=1)

        image_frame = ttk.Frame(image_border)
        image_frame.grid(row=0, column=0, sticky="nsew")
        image_frame.columnconfigure(0, weight=1)
        image_frame.rowconfigure(0, weight=1)

        self.canvas = tk.Canvas(image_frame, highlightthickness=0, borderwidth=0)
        self.canvas.grid(row=0, column=0, sticky="nsew")

        x_scroll = ttk.Scrollbar(image_frame, orient="horizontal", command=self.canvas.xview)
        y_scroll = ttk.Scrollbar(image_frame, orient="vertical", command=self.canvas.yview)
        x_scroll.grid(row=1, column=0, sticky="ew")
        y_scroll.grid(row=0, column=1, sticky="ns")
        self.canvas.configure(xscrollcommand=x_scroll.set, yscrollcommand=y_scroll.set)

        controls = ttk.Frame(main)
        controls.grid(row=1, column=0, sticky="ew", pady=(5, 0))

        ttk.Button(controls, text="−", width=4, command=self.zoom_out).pack(side="left")
        ttk.Button(controls, text="+", width=4, command=self.zoom_in).pack(side="left", padx=5)
        ttk.Button(controls, text="100%", command=self.zoom_reset).pack(side="left")

        self.zoom_label = ttk.Label(controls, text="100%")
        self.zoom_label.pack(side="left", padx=10)
        ttk.Sizegrip(controls).pack(side="right")

    def _bind_events(self):
        self.bind("<<ThemeChanged>>", self._update_canvas_theme)
        self.bind("+", lambda _event: self.zoom_in())
        self.bind("=", lambda _event: self.zoom_in())
        self.bind("-", lambda _event: self.zoom_out())
        self.bind("0", lambda _event: self.zoom_reset())

        self.canvas.bind("<ButtonPress-1>", self._pan_start)
        self.canvas.bind("<B1-Motion>", self._pan_move)
        self.canvas.bind("<MouseWheel>", self._mouse_wheel)
        self.canvas.bind("<Configure>", self._center_image)

    def _update_canvas_theme(self, _event=None):
        background = ttk.Style().lookup("TFrame", "background")
        self.canvas.configure(background=background)

    def _update_image(self):
        width = max(1, int(self.original_image.width * self.zoom))
        height = max(1, int(self.original_image.height * self.zoom))
        resized = self.original_image.resize((width, height), Image.Resampling.LANCZOS)

        self.photo = ImageTk.PhotoImage(resized)
        self.canvas.delete("all")
        self.image_id = self.canvas.create_image(0, 0, image=self.photo, anchor="nw")
        self.canvas.configure(scrollregion=(0, 0, width, height))
        self.zoom_label.configure(text=f"{int(self.zoom * 100)}%")
        self._center_image()

    def _center_image(self, _event=None):
        if self.image_id is None:
            return

        self.canvas.update_idletasks()
        bbox = self.canvas.bbox(self.image_id)
        if not bbox:
            return

        image_width = bbox[2] - bbox[0]
        image_height = bbox[3] - bbox[1]
        canvas_width = self.canvas.winfo_width()
        canvas_height = self.canvas.winfo_height()

        x = max(0, (canvas_width - image_width) // 2) if image_width < canvas_width else 0
        y = max(0, (canvas_height - image_height) // 2) if image_height < canvas_height else 0
        self.canvas.coords(self.image_id, x, y)

    def zoom_in(self):
        self.zoom *= self.ZOOM_STEP
        self._update_image()

    def zoom_out(self):
        self.zoom = max(self.MIN_ZOOM, self.zoom / self.ZOOM_STEP)
        self._update_image()

    def zoom_reset(self):
        self.zoom = 1.0
        self._update_image()

    def _pan_start(self, event):
        self.canvas.scan_mark(event.x, event.y)

    def _pan_move(self, event):
        self.canvas.scan_dragto(event.x, event.y, gain=1)

    def _mouse_wheel(self, event):
        if event.delta > 0:
            self.zoom_in()
        else:
            self.zoom_out()
