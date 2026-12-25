# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
from .font import raise_glyph_limit
from . import Module
from ..compiler import Sealed
from . import _legacy


class TwoEggs(Module):
    title = 'Two eggs (P1-EN + P1-JPtoEN graphics)'
    description = ('One ROM with both English P1 releases: bank-0 code is shared, the graphics differ. The draw primitive '
                   '(0x1023) adds the egg choice to the graphics page index and jumps through a 16-entry page table at '
                   '0x1DC0; JPtoEN pages 14 and 16 are copied whole to 0x19 / 0x1B, the differing rows of pages 13 and 15 '
                   'to 0x1EF0 and 0x1800 / 0x1820. Glyph ids 0x40-0x5F (page index 8) read page 0x18, for new menu text. '
                   'At power-on and after a death an egg-select screen shows the egg with arrows: A flips, B picks. RAM M0A = egg.')
    ram_first = ((0x00A, 'egg chosen'),)
    families = ('P1',); bases = ('P1-EN',)
    exports = ('EggSel',)
    requires = ('helpers',)

    def plan(self, b, p):
        CP = _legacy.get('combo_p1'); isa = __import__('tamakit.isa', fromlist=['x'])
        if b.c.size < 0x2000: raise ValueError('two_eggs needs the emulator16 target')
        if b.c.input_info.get('egg_b', {}).get('id') != 'P1-JPtoEN': raise ValueError('two_eggs needs input "egg_b" = P1-JPtoEN')
        A, B = b.input('base'), b.input('egg_b')
        if A[:0x1000] != B[:0x1000]: raise ValueError('bank 0 of the two eggs differs')
        diff = sorted({a >> 8 for a in range(0x1000, 0x1800) if A[a] != B[a]})
        if diff != [0x13, 0x14, 0x15, 0x16]: raise ValueError(f'graphics pages differ unexpectedly: {diff}')
        b.ram(CP.VAR, 'egg choice (0 = P1-EN, 2 = P1-JPtoEN)')
        asm = lambda prog, org: isa.assemble(prog, org)[0]
        b.write(0x1900, B[0x1400:0x1500], 'JPtoEN graphics page 14')
        b.write(0x1B00, B[0x1600:0x1700], 'JPtoEN graphics page 16')
        b.write(0x1EF0, B[0x13F0:0x1400], 'JPtoEN graphics page 13 row F')
        b.write(0x1800, B[0x1500:0x1510], 'JPtoEN graphics page 15 row 0')
        b.write(0x1820, B[0x1520:0x1530], 'JPtoEN graphics page 15 row 2')
        tab = []
        for v in (0, 1):
            for pg in range(8):
                if v and pg == 3: tab += [('PSET', 0x1A), ('JP', 0x00), ('WORD', 0xFFF), ('WORD', 0xFFF)]
                elif v and pg == 5: tab += [('PSET', 0x1A), ('JP', 0x10), ('WORD', 0xFFF), ('WORD', 0xFFF)]
                else: tab += [('LDM', 'A', 0), ('LDM', 'B', 1), ('PSET', {4: 0x19, 6: 0x1B}[pg] if v and pg in (4, 6) else 0x10 + pg), ('JPBA',)]
        v3 = [('LDM', 'A', 1), ('CPI', 'A', 0xF), ('JPNZ', 'n'), ('LDM', 'A', 0), ('LDM', 'B', 1), ('PSET', 0x1E), ('JPBA',),
              ('label', 'n'), ('LDM', 'A', 0), ('LDM', 'B', 1), ('PSET', 0x13), ('JPBA',)]
        v5 = [('LDM', 'A', 1), ('CPI', 'A', 0), ('JPZ', 'y'), ('CPI', 'A', 2), ('JPNZ', 'n'),
              ('label', 'y'), ('LDM', 'A', 0), ('LDM', 'B', 1), ('PSET', 0x18), ('JPBA',),
              ('label', 'n'), ('LDM', 'A', 0), ('LDM', 'B', 1), ('PSET', 0x15), ('JPBA',)]
        hi = [('POPA',), ('LDM', 'A', 0), ('LDM', 'B', 1), ('JPBA',)]
        b.write(0x1A00, asm(v3, 0x1A00), 'JPtoEN page 13 picker (row F from 0x1EF0)', kind='code')
        b.write(0x1A10, asm(v5, 0x1A10), 'JPtoEN page 15 picker (rows 0 and 2 from 0x18)', kind='code')
        b.write(CP.HIPAGE, asm(hi, CP.HIPAGE), 'page index 8 -> page 0x18', kind='code')
        b.write(0x1DC0, asm(tab, 0x1DC0), 'graphics page table (egg x 8 pages)', kind='code')
        b.expect(0x1020, Sealed(16, '2536b79785be687e'), 'draw primitive bank-1 stub')
        stub = [('PUSHA',), ('LDM', 'A', 2), ('CPI', 'A', 8), ('LDM', 'A', CP.VAR), ('PSET', CP.HIPAGE >> 8 | 0x10), ('JPZ', CP.HIPAGE & 0xFF),
                ('ADD', 'B', 'A'), ('POPA',), ('ADDI', 'B', 0xC), ('PSET', 0x1D), ('JPBA',)]
        b.write(0x1023, asm(stub, 0x1023), 'draw stub: page index + 8 x egg, via the table at 0x1DC0', kind='code')
        # egg select: the old screen loop at 0x02F3 becomes a jump to the EggSel block; callers at 0x0984 / 0x0222
        b.write(CP.EGGSEL, [('JPFAR', 'EggSel')], 'egg select (jump to the new screen)')
        from .scenes import egg_draw           # each egg's own picture (scenes egg backgrounds "A" / "B"), else the edition's egg
        b.block('EggSel', [('label', 'EggSel'), ('CALZ', 0x40), ('CALL', egg_draw(b.c.p)),
               ('LDX', 0x84), ('LDI', 'A', 6), ('LDI', 'B', 2), ('CALL', 'DG'), ('LDX', 0xAC), ('LDI', 'A', 7), ('LDI', 'B', 2), ('CALL', 'DG'),
               ('CALZ', 0x54), ('CALZ', 0x21), ('FAN', 'B', 4), ('JPZ', 'es1'), ('CALZ', 0xBB),
               ('LDX', CP.VAR), ('XORI', 'MX', 2), ('JP', 'EggSel'),
               ('label', 'es1'), ('FAN', 'B', 2), ('JPZ', 'EggSel'), ('RET',)], bank=0)
        sel = CP.EGGSEL & 0xFF
        for a, o, n in ((0x0984, 0x540, 0xE42), (0x0985, 0x552, 0x400 | sel), (0x0986, 0x521, 0xE45), (0x0987, 0xDA2, 0x053),
                        (0x0222, 0x521, 0xE42), (0x0223, 0xD87, 0x400 | sel), (0x0224, 0x722, 0xFFF)):
            b.write(a, [n], 'egg select call (clock screen / after death)', expect=[o])
        raise_glyph_limit(b)
