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
        b.write(0x1F96, [0x197, 0x9CF, 0x912, 0x197], 'sequence B: x = 0x12, looping', expect=_Hook(4, "efef8d5a9f8dbe5bb218e6b0cc452583eb9d1452b615b1c7ab66ad49c82e9d70"))
        b.write(0x1E12, [0x1B0], 'baby eat -> sequence B', expect=_Hook(1, "47dc540c94ceb704a23875c11273e16bb0b8a87aed84de911f2133568115f254"))
        b.write(0x1E16, [0x1B5], 'baby refuse -> sequence B', expect=_Hook(1, "bc5959f43bc6e47175374b6716e53c9a7d72c59424c821336995bad760d9aeb3"))

from ..compiler import Sealed as _Hook
