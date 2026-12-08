"""Application metadata and logging extensions shared by all entry points."""

from __future__ import annotations

import logging

AUTHOR = "Brian Maloney"
VERSION = "2026.12.08"
EMAIL = "bmmaloney97@gmail.com"
INVESTIGATE = 25


def install_investigate_level() -> None:
    """Install ODE's INVESTIGATE logging level once for CLI and GUI."""
    logging.addLevelName(INVESTIGATE, "INVESTIGATE")

    if hasattr(logging.Logger, "investigate"):
        return

    def investigate(self, message, *args, **kwargs):
        if self.isEnabledFor(INVESTIGATE):
            self._log(INVESTIGATE, message, args, **kwargs)

    logging.Logger.investigate = investigate
