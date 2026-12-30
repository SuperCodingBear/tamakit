import os, tempfile
from . import Module
from . import _legacy


def I(*x): return x
def L(n): return ('label', n)


class P2TwoEggs(Module):
    title = 'Two eggs (P2-A-JPtoEN + P2-B-JPtoEN)'
    description = ('One ROM with both English P2 releases (RAM M0A: 0 = A, 2 = B). The bank-0 data tables move to bank 1 '
                   '(remote-fetch stubs left in each page); every 16-word row that differs in P2-B (graphics and tables) '
                   'is copied to a free row of pages 18-1C, found by a search that also keeps whole rows for the menu '
                   'names, card tiles and slot reels; the draw primitive and table fetches pick the B rows for egg B. '
                   'The four bank-0 words that differ in P2-B become small routines that test the egg. Egg select at '
                   'power-on and after a death: A flips, B picks.')
    ram_first = ((0x00A, 'egg chosen'),)
    families = ('P2',); bases = ('P2-A-JPtoEN',)
    requires = ('helpers',)
    exports = ('EggSel',)

    def plan(self, b, p):
        if b.c.size < 0x2000: raise ValueError('p2_two_eggs needs the emulator16 target')
        if b.c.input_info.get('egg_b', {}).get('id') != 'P2-B-JPtoEN': raise ValueError('p2_two_eggs needs input "egg_b" = P2-B-JPtoEN')
        BP = _legacy.get('combo_p2')
        A, B = b.input('base'), b.input('egg_b')
        files = {'Tamagotchi-P2-A-JPtoEN.bin': A, 'Tamagotchi-P2-B-JPtoEN.bin': B}
        old_load, old_alloc, old_place = BP.load, BP.Bank1.alloc, BP.place
        code = set()                                     # every word the layer places as code goes through these two
        def alloc(self, n, lo=0x1800, hi=0x2000):
            a = old_alloc(self, n, lo, hi); code.update(range(a, a + n)); return a
        def place(out_, W, prog, org, lo, hi, *rest):
            code.update(range(org, org + sum(1 for x in prog if x[0] != 'label'))); return old_place(out_, W, prog, org, lo, hi, *rest)
        BP.load = lambda path: list(files[os.path.basename(path)]); BP.Bank1.alloc = alloc; BP.place = place
        try:
            with tempfile.TemporaryDirectory() as d: out, pmap, lay = BP.build(os.path.join(d, 'base.bin'))
        finally: BP.load, BP.Bank1.alloc, BP.place = old_load, old_alloc, old_place
        b.shared['p2_layout'] = lay
        b.shared['p2_egg_b_rows'] = pmap               # page -> {row: (page, row)}: where egg B reads its differing rows
        b.ram(BP.VAR, 'egg choice (0 = P2-A, 2 = P2-B)')
        base = b.out
        for pg, (a0, a1, q) in BP.TABLES.items(): b.release(a0, a1, f'table page {pg:02X} moved to bank 1')
        stock = list(A) + [0xFFF] * (len(out) - len(A))
        run = None
        def kind_of(a):
            if a < 0x1000 and b.c.base_class(a) in 'CJu': return 'code'
            return 'code' if a in code else 'data'
        def flush():
            if run: b.write(run[0], run[1], 'two eggs: ' + ('remote fetch, draw dispatch' if run[2] == 'code' else 'moved tables / egg-B rows'), kind=run[2])
        for a in range(len(out)):
            if a == 0x0417: continue                                         # sleep Z fix: its own module
            if out[a] != stock[a] and not (out[a] == 0xFFF and b.c.ledger.state[a] == 'free'):
                if out[a] == 0xFFF: raise ValueError(f'unexpected cleared word 0x{a:04X}')
                k = kind_of(a)
                if run and run[0] + len(run[1]) == a and run[2] == k: run[1].append(out[a])
                else: flush(); run = [a, [out[a]], k]
        flush()
        # rows kept for the games' pictures (filled by the modules that draw them)
        gq, g0 = lay['glyph']; cq, c0, rb, rby = lay['card']; sq, s0 = lay['slot']
        for r in range(g0, g0 + 6): b.hold(gq << 8 | r << 4, gq << 8 | r << 4 | 15, 'game_menu', 'menu name glyph rows')
        for r in list(range(c0, c0 + 4)) + [rb, rby]: b.hold(cq << 8 | r << 4, cq << 8 | r << 4 | 15, 'cards_p2', 'card tile rows')
        for r in range(s0, s0 + 5): b.hold(sq << 8 | r << 4, sq << 8 | r << 4 | 15, 'slots', 'slot reel rows')
        # P2-B's four bank-0 words, chosen by the egg at run time
        CGP = _legacy.get('combo_games_p2')
        isb, poop, ms1, ms2, sc = CGP.egg_b_patches()
        b.block('vPoop', poop, bank=0)
        b.block('vB0', ms1 + ms2 + isb, within=(0x0B00, 0x0BFF))
        b.block('vSc', sc, within=(0x0C00, 0x0CFF))
        b.write_later(0x0781, 2, lambda Lb: [0xE40 | Lb['vPoop'] >> 8, 0x400 | Lb['vPoop'] & 0xFF], 'poop picture: A or B', expect=_Hook(2, "0810b32c5a35e074780ae0e1ddae30fe299567fd4393837184b94316cd1e42dd"))
        b.write_later(0x0BF6, 1, lambda Lb: [0x400 | Lb['vMs1'] & 0xFF], 'egg-B variant 0x0BF6', expect=_Hook(1, "9d0ef8a2459cd5e9b2b3aeea34f99f25fe7beea5b05d1b0bb6d12e01924cb836"))
        b.write_later(0x0BFB, 1, lambda Lb: [Lb['vMs2'] & 0xFF], 'egg-B variant 0x0BFB', expect=_Hook(1, "7f774bb46e7e342a2d9d0514b27cee622012f7415645345054f8cd31e1dda661"))
        b.write_later(0x0CF7, 1, lambda Lb: [0x400 | Lb['vSc'] & 0xFF], 'egg-B variant 0x0CF7', expect=_Hook(1, "a8d8e1058198b5837eb5cb11f12e9e188231565913f04f54fa3995b1dda91083"))
        # egg select (same screen as the P1 all-in-one), called directly from the clock screen and after a death
        with _legacy.cg_for(b) as CG: es = CG.shared(b.input(), b.family)['EggSel']
        from .scenes import egg_draw           # each egg's own picture (scenes egg backgrounds "A" / "B"), else the edition's egg
        draw = egg_draw(b.c.p)
        if draw != 0x0486: es = [('CALL', draw) if tuple(x) == ('CALL', 0x0486) else x for x in es]
        b.block('EggSel', es, bank=0)
        hook = lambda Lb: [0xE40 | Lb['EggSel'] >> 8, 0x400 | Lb['EggSel'] & 0xFF]
        b.write_later(0x0984, 2, hook, 'clock screen: egg select', expect=_Hook(2, "b3c969d5f440cbd5d55307f73583861d0050d83fab6aaa7477e09295966c6430"))
        b.write(0x0986, [0xE45, 0x053], 'clock screen: then PSET 05; JP 0553', expect=_Hook(2, "c86c805e37a2f11fc8e5db7b21c32398c8ec92c13f774f839b780f5dc09c607d"))
        b.write_later(0x0222, 2, hook, 'after a death: egg select', expect=_Hook(2, "624e289a99d89a21afd1dc2bdd2fecda15b3be9bbe84ce1ac98c8af8661d7370"))
        b.write(0x0224, [0xFFF], 'after a death', expect=_Hook(1, "10cf6e091057291d955484dbe5de65d2070299e28784ae956015fee9b5510d5c"))

from ..compiler import Sealed as _Hook
