# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
from . import Module


class GuessP1(Module):
    title = 'GUESS on P2 (the P1 left/right game)'
    description = ("P1's stock left/right game copied word for word from P1-EN to 0x0B24-0x0BE4 (same offsets in page 0B, "
                   "freed by the table move), its outside calls re-pointed to P2's routines. P2 characters look left/right "
                   'once per loop like P1 (pose timer M5F cleared before each draw) using their own copy of the "no" look '
                   '(unused state C), so the baby stays lined up. After a game, back to the game menu.')
    families = ('P2',)
    requires = ('game_menu',)   # and the tables moved (bank1_tables or p2_two_eggs)
    amends = ('p2_two_eggs', 'bank1_tables', 'p2_baby_eat_fix')
    max_state = 0xC        # the 'no' look copied to state C
    acknowledge = {('W-DEADCODE', 0x0B59): "calls P1's round routine at 0x0900, which the P2 ROM still contains but never uses itself"}

    def plan(self, b, p):
        if 'p2_layout' not in b.shared: raise ValueError('guess_p1 needs the tables moved to bank 1 (it uses the freed page 0B): add bank1_tables (one egg) or p2_two_eggs')
        pi = b.c.input_info.get('p1', {})
        if (pi.get('layout') or pi.get('id')) != 'P1-EN': raise ValueError('guess_p1 needs input "p1" = an English P1 (P1-EN or P1-EN-retail)')
        P1 = b.input('p1')
        g = [P1[a] for a in range(0x0624, 0x06E5)]
        fix = {0x0B2E: (0xE25, 0xE2C), 0x0B61: (0xE25, 0xE2C),          # look = state C (own copy of 'no')
               0x0B9D: (0x4F5, 0x4F2), 0x0BB2: (0x4E5, 0x4E2), 0x0BBE: (0x4E5, 0x4C5),   # score text, hunger+4, weight clamp
               0x0B69: (0x540, 0x4E4), 0x0BD7: (0x6E4, 0x6E7), 0x0BE3: (0x4A5, 0x0A5), 0x0BE4: (0xFDF, 0xB5F)}  # look speed
        for a, (o, n) in fix.items():
            if g[a - 0x0B24] != o: raise ValueError(f'P1 GUESS word at 0x{a:04X} is not the expected {o:03X}')
            g[a - 0x0B24] = n
        for a, w in ((0x0BBD, 0xE46), (0x0B9C, 0xE4C), (0x0BB1, 0xE4C), (0x0BE2, 0xE47)):
            if g[a - 0x0B24] != w: raise ValueError(f'P1 GUESS word at 0x{a:04X} is not the expected {w:03X}')
        b.write(0x0B24, g, 'P1 GUESS copied to page 0B (P2 routines, state-C look, look speed)', kind='code')
        b.write(0x0BE5, [0xE20, 0x540, 0xFDF], 'look speed: LD MX,0 (M5F); CALZ 40; RET', kind='code')
        b.write(0x0B1E, [0xE46, 0x600 & 0xFF], "P1 'no' -> P2 0x0600", kind='code')
        b.write(0x0B22, [0xE46, 0x604 & 0xFF], "P1 'back' -> P2 0x0604", kind='code')
        b.block('gsEnd', [('label', 'gsEnd'), ('JP', 'GMenu')], within=(0x0B00, 0x0BFF))
        b.write_later(0x0BC4, 1, lambda Lb: [0x600 | Lb['gsEnd'] & 0xFF], 'GUESS end -> game menu', expect=[0x626])
        # state C = copy of state 6 in both per-state tables (bank 1); the baby keeps the stock position there
        for c in range(12):
            for t in (0x1D00, 0x1E00):
                a = t + c * 16
                b.write(a + 0xC, [b.out[a + 6]], f'char {c} state C = state 6', expect=[0x100])
        b.write(0x1E1C, [0x105], 'baby state C: stock position (x = 0x10)', expect=[b.out[0x1E16]])
