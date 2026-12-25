# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""What this copy of TamaKit accepts.

PUBLIC: the public release. It loads only Bandai's own dumps: Tamagotchi P1 (Japanese), P2 (Japanese) and Bandai's
retail English P1, in any layout the kit recognises (byte-swapped, 16 KB-padded, packed 12-bit), plus the other Bandai
pets on the same chip family (Angel, Umino, Mothra, Digital Monster …) on the Other pets page. Fan translation ROMs
and the editions built from them are not part of it.

This is the public copy."""
import os
PUBLIC = True
BANDAI_SOURCES = ('original dump', 'Bandai retail English P1 (1997)')
