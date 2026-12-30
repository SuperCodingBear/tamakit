from . import Module
from . import _legacy


class Bank1Tables(Module):
    title = 'Move bank-0 data tables to bank 1'
    description = ('16 KB builds: the data tables at the ends of pages 09-0D move to free bank-1 pages (same offsets), '
                   'fetched through 4-word remote-fetch stubs left in each bank-0 page; frees about 600 bank-0 words '
                   'for code. Bank-1 entries are 5 words each at 0x1C80; return stub POP F; RET at 0x0A04. '
                   'On P2 (one egg) it also lays out rows of pages 18-1A for the games (menu names, card tiles, slot '
                   'reels), as p2_two_eggs does for the two-egg build; the two are not used together.')
    families = ('P1', 'P2')
    P2_LAYOUT = dict(glyph=(0x18, 0), card=(0x19, 0, 4, 5), slot=(0x1A, 0), handler_row=6)
    exports = ()

    def plan(self, b, p):
        if b.c.size < 0x2000: raise ValueError('bank1_tables needs the emulator16 target (it uses pages 1C-1F)')
        CP = _legacy.get('combo_p1'); isa = __import__('tamakit.isa', fromlist=['x'])
        p2 = b.family == 'P2'
        if p2:
            if 'p2_two_eggs' in [e['use'] for e in b.c.p['modules']]:
                raise ValueError('p2_two_eggs moves the tables itself: use one of the two, not both')
            CP2 = _legacy.get('combo_p2')
            TABLES, SINGLE = CP2.TABLES, CP2.SINGLE
        else:
            TABLES, SINGLE = CP.TABLES, ((0x0ABD, 0x0A), (0x0C79, 0x0C), (0x0D7D, 0x0D))
        A = list(b.out)
        moved = {}
        for pg, (a0, a1, q) in TABLES.items():
            for a in range(a0, a1 + 1): moved[q << 8 | a & 0xFF] = A[a]
        for pg, (a0, a1, q) in TABLES.items():
            b.write(q << 8 | a0 & 0xFF, [A[a] for a in range(a0, a1 + 1)], f'table page {pg:02X} moved to {q:02X}')
            b.release(a0, a1, f'table page {pg:02X} moved to bank 1', moved=True)    # earlier edits (sprites, tables) moved with it
        def asm(prog, org): return isa.assemble(prog, org)[0]
        for k, (pg, rf) in enumerate(sorted(CP.RF.items())):
            e = CP.ENTRY + 5 * k; q = TABLES[pg][2]
            b.write(rf, asm([('PUSHF',), ('DI',), ('PSET', 0x10 | e >> 8 & 0xF), ('JP', e & 0xFF)], rf), f'remote fetch page {pg:02X}', kind='code')
            b.write(e, asm([('CALL', (e + 3) & 0xFF), ('PSET', CP.BK >> 8), ('JP', CP.BK & 0xFF), ('PSET', 0x10 | q & 0xF), ('JPBA',)], e), f'bank-1 entry page {q:02X}', kind='code')
        b.write(CP.BK, asm([('POPF',), ('RET',)], CP.BK), 'remote fetch return (POP F; RET)', kind='code')
        b.shared['table_return'] = CP.BK
        for a, pg in {0x0480: 0x0B, 0x0482: 0x09, 0x0484: 0x0B, 0x04E3: 0x0B, 0x04E5: 0x09}.items():
            b.write(a, [0xE40 | CP.RF[pg] >> 8, CP.RF[pg] & 0xFF], f'table lookup page {pg:02X} via remote fetch', expect=b.input("base")[a:a+2])
        for a, pg in SINGLE:
            b.write(a, [CP.RF[pg] & 0xFF], f'table lookup page {pg:02X} via remote fetch', expect=_Hook(1, "d89eb40e675438426096a36db30e13b89da0fe390e12cf63869aa189b6623b4e"))
        if p2:                              # rows for the games' pictures, as p2_two_eggs keeps them in its build
            L = self.P2_LAYOUT; b.shared['p2_layout'] = {k: L[k] for k in ('glyph', 'card', 'slot')}
            # Each name takes three eight-word glyphs. Move the handler
            # beyond the last full or partial 16-word row of letters.
            count = max((len(e.get('params', {}).get('games') or []) for e in b.c.p['modules']
                         if e['use'] == 'game_menu'), default=0)
            rows = max(L['handler_row'], (3*count+1)//2)
            b.shared['p2_glyph_handler'] = (L['glyph'][0], rows)
            gq, g0 = L['glyph']; cq, c0, rb, rby = L['card']; sq, s0 = L['slot']
            for r in range(g0, g0 + rows): b.hold(gq << 8 | r << 4, gq << 8 | r << 4 | 15, 'game_menu', 'menu name glyph rows')
            # Compact builds can place code in the rows of absent legacy
            # games. Compiled games allocate their own pictures separately.
            reserve = {m['use'] for m in b.c.p['modules']} if b.c.p.get('compact_games') else {'cards_p2','slots'}
            if 'cards_p2' in reserve:
                for r in list(range(c0, c0 + 4)) + [rb, rby]: b.hold(cq << 8 | r << 4, cq << 8 | r << 4 | 15, 'cards_p2', 'card tile rows')
            if 'slots' in reserve:
                for r in range(s0, s0 + 5): b.hold(sq << 8 | r << 4, sq << 8 | r << 4 | 15, 'slots', 'slot reel rows')

from ..compiler import Sealed as _Hook
