# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
from . import Module
from . import _legacy


class Slots(Module):
    title = 'SLOTS minigame (menu version)'
    description = ('Three reels of 5 symbols (7, cake, skull, BAR, heart); B stops the next reel, 15 s idle stops it by '
                   'itself. 777 = full hunger, three of a kind = +1 hunger, three skulls = no happy hearts and a discipline '
                   'call, two skulls = -1 happy heart. C while spinning acts like the idle timeout: the rest stop silently, '
                   'the result counts, then the game leaves quietly. Symbol pictures: bank-1 page 1C rows A-E.')
    families = ('P1', 'P2')   # P2: needs a layout from bank1_tables (one egg) or p2_two_eggs
    requires = ('helpers', 'game_menu')
    exports = ('Slots',)
    params = {'quiet_timeout': True, 'symbols': None}   # symbols: 5 pictures of 8 rows x 6 ('#' = dot), strip order 7, cake, skull, BAR, heart; None = as shipped

    def plan(self, b, p):
        CG = _legacy.get('combo_games'); GS = _legacy.get('game_slots'); isa = __import__('tamakit.isa', fromlist=['x'])
        with _legacy.cg_for(b) as CGx: main, body = CGx.slots(quiet_timeout=p['quiet_timeout']); row0 = CGx.SLOT_ROW0
        if b.family == 'P1':
            spage = 0x1C
            b.block('main', main, bank=0)
            b.block('Body', body, bank=0)
        else:
            # P2: the frame columns are drawn from bank 1 (slot page) through RFS; the game is cut in three blocks
            spage = b.shared['p2_layout']['slot'][0]
            ba, _ = b.place_now([x for x in body if x[0] != 'label'], spage << 8, spage << 8 | 0xFF, 'slot frame columns (through RFS)')
            via = [('LDI', 'B', ba >> 4 & 0xF), ('LDI', 'A', ba & 0xF), ('CALL', 'RFS')]
            main = [y for x in main for y in (via if x == ('CALL', 'Body') else [x])]
            i1, i2 = main.index(('label', 'Done')), main.index(('label', 'sDraw'))
            b.block('sm1', main[:i1], bank=0); b.block('sm2', main[i1:i2], bank=0); b.block('sm3', main[i2:], bank=0)
        syms = p['symbols'] or [GS.SYMBOLS[i] for i in range(5)]
        if len(syms) != 5 or any(len(sy) != 8 or any(len(r) != 6 for r in sy) for sy in syms):
            raise ValueError('slots symbols: 5 pictures, each 8 rows of 6 characters')
        for s in range(5):
            top, bot = GS.window(syms[s])
            for k, h in enumerate(CG.tile_halves(top + bot)):
                a = spage << 8 | (row0 + s) << 4 | 4 * k
                b.write(a, isa.assemble(h, a)[0], f'slot symbol {s} quarter {k}')
