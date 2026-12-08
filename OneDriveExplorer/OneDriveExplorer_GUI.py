# OneDriveExplorer
# Copyright (C) 2025
#
# Desktop entry point. GUI composition and commands live under ode.gui.

from ode.gui.application import main


if __name__ == "__main__":
    import multiprocessing

    multiprocessing.freeze_support()
    main()
