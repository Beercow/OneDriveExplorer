"""OneDriveExplorer messages dialog."""

from .content import MessageContentMixin
from .export import MessageExportMixin
from .layout import MessageLayoutMixin
from .lifecycle import MessageLifecycleMixin


class Messages(
    MessageLayoutMixin,
    MessageContentMixin,
    MessageExportMixin,
    MessageLifecycleMixin,
):
    """Display, manage, and export OneDriveExplorer log messages."""
    def __init__(
        self,
        root,
        application_path,
        log_capture_string,
        message,
        message_images,
        info_img,
        error_img,
    ):
        self.root = root
        self.application_path = application_path
        self.log_capture_string = log_capture_string
        self.message = message
        self.message_images = message_images
        self.info_img = info_img
        self.error_img = error_img

        self.initialize_window()
