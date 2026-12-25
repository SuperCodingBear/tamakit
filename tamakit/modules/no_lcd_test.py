# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
from . import Module


class NoLcdTest(Module):
    title = 'Remove the hidden LCD test mode'
    description = ('Holding A at power-on no longer starts the developer LCD test (all dots, checkerboards); the '
                   'game always boots normally. Its code is freed for other modules: 61 words on P1-EN / P1-JPtoEN, '
                   '70 on P1J and the P2 bases (with the dead debug code after it). The test is entered only by the '
                   'JPZ at 0x023F (checked on all 7 bases: no other jump or call reaches it), which becomes a NOP5 (0xFFB, not the 0xFFF that marks free words).')
    families = ('P1', 'P2')

    def plan(self, b, p):
        isa = __import__('tamakit.isa', fromlist=['x'])
        W = b.input('base'); D = lambda a: isa.decode(W[a])
        if [D(a) for a in (0x023D, 0x023E)] != [('LDX', 0x70), ('CPI', 'MX', 3)] or D(0x023F)[0] != 'JPZ':
            raise ValueError('no_lcd_test: the power-on check at 0x023D-0x023F is not the known one on this base')
        lo = 0x0200 | D(0x023F)[1]
        hi = next((a for a in range(lo, 0x0400) if D(a) == ('LDI', 'A', 0) and D(a + 1) == ('CALZ', 0xED) and D(a + 2) == ('CALZ', 0x40)), None)
        if hi is None or hi - lo not in (61, 70): raise ValueError(f'no_lcd_test: the test code from 0x{lo:04X} does not end as measured')
        for a in range(0x1800):                  # nothing but 0x023F may lead into it (as measured on every base)
            if lo <= a < hi or a == 0x023F: continue
            op = D(a); page = a & 0x1F00
            if a and D(a - 1)[0] == 'PSET': page = (D(a - 1)[1] & 0x1F) << 8
            if op[0] in ('JP', 'CALL', 'JPZ', 'JPNZ', 'JPC', 'JPNC') and lo <= (page | op[1]) < hi:
                raise ValueError(f'no_lcd_test: 0x{a:04X} also jumps into the test code; not removed')
        b.write(0x023F, [isa.encode('NOP5')], 'power-on: never enter the LCD test (was JPZ to it)', expect=[W[0x023F]], kind='code')
        b.release(lo, hi - 1, 'the LCD test mode, removed by no_lcd_test')
        b.note(f'LCD test removed: 0x{lo:04X}-0x{hi - 1:04X} ({hi - lo} words) free')
