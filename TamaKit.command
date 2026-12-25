#!/bin/sh
# macOS: double-click to open the TamaKit app (needs Python 3 from python.org or Homebrew)
cd "$(dirname "$0")" && exec python3 -m tamakit app
