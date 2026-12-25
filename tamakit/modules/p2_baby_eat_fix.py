# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
from . import Module
from ..compiler import Sealed


class P2BabyEatFix(Module):
    title = 'P2 baby eats 1 px to the right'
    description = ('The P2 baby touched the meal / snack while eating. Its eating animation is shared with chars 2, 4 and 9, '
                   'so the baby gets its own copy in unused position-sequence slots 0x1F96-0x1F99 (sequence B, x = 0x12) and '
                   'its eat (state 2) and refuse (state 6) entries point there. Needs the tables moved to bank 1.')
    families = ('P2',)
    requires = ()   # the tables moved: bank1_tables or p2_two_eggs
    amends = ('p2_two_eggs', 'bank1_tables')

    def plan(self, b, p):
        if 'p2_layout' not in b.shared: raise ValueError('p2_baby_eat_fix needs the tables moved to bank 1: add bank1_tables (one egg) or p2_two_eggs before it')
        b.expect(0x1F9B, Sealed(3, 'bff2f95f71946aeb'), 'stock baby eating sequence (moved table)')
        b.write(0x1F96, [0x197, 0x9CF, 0x912, 0x197], 'sequence B: x = 0x12, looping', expect=[0x100] * 4)
        b.write(0x1E12, [0x1B0], 'baby eat -> sequence B', expect=[0x100])
        b.write(0x1E16, [0x1B5], 'baby refuse -> sequence B', expect=[0x105])
