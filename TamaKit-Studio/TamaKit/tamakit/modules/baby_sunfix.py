from . import Module
from ..compiler import Sealed
from . import _legacy


class BabySunFix(Module):
    title = 'Baby sun / puff position fix'
    description = ('The happy sun (overlay 0x23) and angry puffs (0x24-0x25) are drawn at the adult position for the baby. '
                   'A 12-word routine, hooked at 0x08E2-0x08E3, lowers them like the other baby overlays.')

    def plan(self, b, p):
        SE = _legacy.get('game_slots_en')
        b.expect(0x08DF, Sealed(6, 'ffdc635a5a57e05c'), 'baby overlay code')
        b.block('SunFix', [('label', 'SunFix')] + [('WORD', 0)] * 12, bank=0)
        def fill(bb, L):
            sf = L['SunFix']
            bb.c.out[sf:sf + 12] = SE.sunfix(sf)          # page-local branches: needs the final address
        b.after_link(fill)
        b.write_later(0x08E2, 2, lambda L: [0xE40 | L['SunFix'] >> 8, L['SunFix'] & 0xFF], 'hook to the fix', expect=_Hook(2, "f2bea268ab8398b830e128084a1400d0193c20d90ac9b4337aa6303aede01b5c"))

from ..compiler import Sealed as _Hook
