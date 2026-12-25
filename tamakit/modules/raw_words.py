# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
from . import Module


class RawWords(Module):
    title = 'Raw words (checked)'
    description = ('Writes given 12-bit words at given addresses, each only if the base holds the stated old word there. '
                   'Used by edition builds for graphics outside the pose tiles and small graphics (e.g. English P1\'s '
                   'food pictures). params: {"words": {"0x1505": ["900", "942"]}} (old, new), "kind": "data" | "code"}')
    families = ('P1', 'P2')
    params = {'words': {}, 'kind': 'data', 'why': 'edition graphics'}

    def plan(self, b, p):
        for k, (old, new) in sorted(p['words'].items()):
            a = int(k, 16)
            b.write(a, [int(new, 16)], p['why'], expect=[int(old, 16)], kind=p['kind'])
