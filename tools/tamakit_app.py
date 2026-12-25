# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Entry point of the packaged app (tools/build_desktop.py): with no arguments it opens the app window;
otherwise it is the tamakit command line (e.g. `TamaKit gui --no-open`)."""
import sys
from tamakit.__main__ import main

if __name__ == '__main__':
    sys.exit(main(sys.argv[1:] or ['app']))
