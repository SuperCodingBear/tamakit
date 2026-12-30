from . import Module
from . import _legacy


class Helpers(Module):
    title = 'Minigame helpers'
    description = ('Routines shared by the added minigames: discipline-call check (Disc), hearts intro (Intro / Show), '
                   'win / lose reactions (WinY / LoseY / React), happy -1 heart (Lose1), weight -1 (Weight), quit with a beep '
                   '(Quit), draw a small glyph (DG), and RFS: call into bank-1 page 1C graphics with interrupts off '
                   '(bank-1 entry at 0x1C99 returns through POP F; RET at 0x0A04). Hearts picture for the intro at 0x0E52.')
    families = ('P1', 'P2')   # P2: needs a layout from bank1_tables (one egg) or p2_two_eggs
    requires = ('overlay_repack',)
    exports = ('Disc', 'Intro', 'Show', 'WinY', 'LoseY', 'React', 'Lose1', 'Weight', 'Quit', 'RFS', 'DG')

    def plan(self, b, p):
        CG = _legacy.get('combo_games'); CP = _legacy.get('combo_p1'); G2 = _legacy.get('game_cards2')
        isa = __import__('tamakit.isa', fromlist=['x'])
        if b.family == 'P1':
            e = CG.ENTRY_S
            b.write(e, [0x400 | (e + 3) & 0xFF, 0xE40 | CP.BK >> 8, CP.BK & 0xFF, 0xFE8], 'bank-1 entry for RFS (page 1C)', kind='code')
        else:                       # P2: in the slot-reel page chosen by the egg-B row search, first free 4 words
            if 'p2_layout' not in b.shared:
                raise ValueError('on P2, helpers (and the games and modules that need it) builds on rows of the second half '
                                 'that bank1_tables (one egg, 16 KB) or p2_two_eggs (P2-A + P2-B) lay out: put one of them before helpers')
            sq = b.shared['p2_layout']['slot'][0]
            e, _ = b.place_now([('CALL', 't'), ('PSET', CP.BK >> 8), ('JP', CP.BK & 0xFF), ('label', 't'), ('JPBA',)],
                               sq << 8, sq << 8 | 0xFF, f'bank-1 entry for RFS (page {sq:02X})')
        b.shared['rfs_entry'] = e
        with _legacy.cg_for(b) as CGx: sh = CGx.shared(b.input(), b.family)
        for k in ('Disc', 'Intro', 'React', 'Lose1', 'Weight', 'Quit', 'RFS', 'DG'):
            b.block(k, sh[k], bank=0)
        intro = 0x638 if b.family == "P1" else 0x61a
        b.write(CG.HEARTS, list(b.input()[intro:intro+7])+[isa.encode("RETD", [b.input()[intro+7]&255])], 'hearts picture for the intro (freed by the overlay repack)')
