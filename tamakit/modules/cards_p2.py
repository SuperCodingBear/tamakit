# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
from . import Module
from . import _legacy
from .cards_hilo import card_glyphs


class CardsP2(Module):
    title = 'CARDS minigame (P2)'
    description = ('Card Match for P2 (same engine as the P1 version, without the HI-LO mode: P2 has its own stock HI-LO). '
                   "P2's baby watches the cards (its side tile from the base ROM); the arrow is P2's own, raised 1 px. "
                   'Tiles live in bank 1 (rows kept by the egg-B row search), drawn through a bank-1 entry in that page.')
    families = ('P2',)
    requires = ('helpers', 'game_menu')   # and a P2 layout (bank1_tables or p2_two_eggs)
    exports = ('Card',)
    params = {'shapes': None, 'back': None}   # as cards_hilo

    def plan(self, b, p):
        CGP = _legacy.get('combo_games_p2'); BP = _legacy.get('combo_p2'); isa = __import__('tamakit.isa', fromlist=['x'])
        if 'p2_layout' not in b.shared: raise ValueError('cards_p2 needs a P2 layout: add bank1_tables (one egg) or p2_two_eggs')
        b.ram(0x0B, 'card game mode (0 = cards, 1 = higher/lower)')     # as cards_hilo: no rule variable may take it
        lay = b.shared['p2_layout']; cq, c0, rb, rby = lay['card']
        ent, _ = b.place_now([('CALL', 't'), ('PSET', BP.BK >> 8), ('JP', BP.BK & 0xFF), ('label', 't'), ('JPBA',)],
                             cq << 8, cq << 8 | 0xFF, f'bank-1 entry for the card tiles (page {cq:02X})')
        old = CGP.ENTRY_C; CGP.ENTRY_C = ent
        try: main, draw, arrows, face, offs, score = CGP.cards(lay)
        finally: CGP.ENTRY_C = old
        i3, i4 = main.index(('label', 'NoA')), main.index(('label', 'Miss'))
        for name, prog in (('cm1', main[:i3]), ('cm2', main[i3:i4]), ('cm3', main[i4:]), ('draw', draw), ('arrows', arrows),
                           ('face', face), ('Offs', offs), ('Score', score)):
            b.block(name, prog, bank=0)
        G = card_glyphs(b.input('base'), p['shapes'], p['back'])
        cols = lambda gid: [sum(1 << y for y in range(8) if G[gid][y][x] == '#') for x in range(8)]
        halves = lambda c: [[('LBPX', x) for x in c[:3]] + [('RETD', c[3])], [('LBPX', x) for x in c[4:7]] + [('RETD', c[7])]]
        def tile(r, a, c, what):
            for k, h in enumerate(halves(c)):
                ad = cq << 8 | r << 4 | a + 4 * k
                b.write(ad, isa.assemble(h, ad)[0], f'card tile: {what}')
        for s in range(4): tile(c0 + s, 0, cols(0x35 + s), f'shape {s} bottom'); tile(c0 + s, 8, cols(0x3C + s), f'shape {s} top')
        tile(rb, 0, cols(0x17), 'back top'); tile(rb, 8, cols(0x30), 'back bottom')
        left = _legacy.get('game_cards_p2').big_tile(b.input('base'), 0x00)[4:12]
        tile(rby, 0, left, 'baby left'); tile(rby, 8, left[::-1], 'baby right')
