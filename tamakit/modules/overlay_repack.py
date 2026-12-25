# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
from . import Module
from . import _legacy


class OverlayRepack(Module):
    title = 'Overlay table repack'
    description = ('Drops unused small overlays (ids 1 and 7 by default) from the overlay list at page 0E and packs the '
                   'rest, freeing words at the end of 0x0E0E-0x0E59 (0x0E52-0x0E59 on P1). Dropped ids show overlay 0 (blank).')
    families = ('P1', 'P2')
    params = {'drop': [1, 7]}

    def plan(self, b, p):
        W = b.out
        new, flo, fhi, rep = _legacy.get('overlay_repack').repack(W, set(p['drop']))
        changed = [a for a in range(0x0E00, 0x0E5A) if new[a] != W[a]]
        for a in changed:
            if a < flo: b.write(a, [new[a]], 'overlay table', expect=[W[a]])
        b.release(flo, fhi, 'overlays packed')
        b.note(f'free after repack: 0x{flo:04X}-0x{fhi:04X}')
