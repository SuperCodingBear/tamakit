# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Where the legacy build scripts find base ROMs, the emulator, scratch space and data (no absolute paths)."""
import os
LEGACY = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(LEGACY)
ROMS = os.environ.get('TAMAKIT_ROMS', os.path.join(REPO, 'roms'))
EMU = os.environ.get('TAMAKIT_EMU', os.path.join(REPO, 'build', 'emu', 'tamacov'))
TMP = os.environ.get('TAMAKIT_TMP', os.path.join(REPO, 'build', 'tmp'))
DATA = os.path.join(LEGACY, 'data')
DERIVED = os.path.join(REPO, 'build', 'derived')
os.makedirs(TMP, exist_ok=True)
def rom(name): return os.path.join(ROMS, name)
