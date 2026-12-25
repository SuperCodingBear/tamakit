# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
from . import Module
from . import _legacy


class OverlaysBank1(Module):
    title = 'Move the overlay table to bank 1 (more bank-0 room)'
    description = ('16 KB builds: the overlay table (the small graphics drawn beside the pet, 0x0E00-0x0E59) moves to a '
                   'bank-1 page at the same offsets, read through a remote fetch like the other moved tables; about 85 '
                   'bank-0 words become free for game code. Needs the door bank1_tables (or p2_two_eggs) installs: put it '
                   'after that one, after overlay_repack and tables, before the game modules.')
    families = ('P1', 'P2')
    LO, HI, FETCH = 0x0E00, 0x0E59, 0x0E0D

    def plan(self, b, p):
        from .. import isa
        mods = [e['use'] for e in b.c.p['modules']]
        if b.c.size < 0x2000: raise ValueError('overlays_bank1 needs the emulator16 target (16 KB)')
        mover = 'p2_two_eggs' if 'p2_two_eggs' in mods else 'bank1_tables'
        if mover not in mods or mods.index(mover) > mods.index(self.id): raise ValueError(f'overlays_bank1: put it after {mover} (it uses that module\'s remote-fetch door)')
        for m in ('overlay_repack', 'tables'):
            if m in mods and mods.index(m) > mods.index(self.id): raise ValueError(f'overlays_bank1: put it after {m} (that module changes the table where it is now)')
        if b.out[self.FETCH] != 0xFE8: raise ValueError(f'overlays_bank1: 0x{self.FETCH:04X} is not the overlay fetch (JPBA) on this ROM')
        BK = _legacy.get('combo_p1').BK
        words = {a: b.out[a] for a in range(self.LO, self.HI + 1) if a != self.FETCH and b.c.ledger.state[a] != 'free'}
        offs = [a & 0xFF for a in words]
        mods = [e['use'] for e in b.c.p['modules']]
        lo = 0x19 if any(m in mods for m in ('game_menu', 'two_eggs', 'p2_two_eggs')) else 0x18   # page 18: letter pages and egg rows
        q = next((q for q in range(lo, b.c.size >> 8) if all(b.c.ledger.state[q << 8 | o] == 'free' for o in offs)), None)
        if q is None: raise ValueError('overlays_bank1: no second-half page has offsets 00-59 free (put it before the modules that fill bank 1)')
        run = []
        for a in sorted(words) + [None]:
            if run and (a is None or a != run[-1] + 1):
                b.write(q << 8 | run[0] & 0xFF, [words[x] for x in run], 'overlay table (moved from page 0E)', kind='data'); run = []
            if a is not None: run.append(a)
        for a in sorted(words): b.release(a, a, 'overlay table moved to bank 1', moved=True)
        e, _ = b.place_now([('CALL', 't'), ('PSET', BK >> 8), ('JP', BK & 0xFF), ('label', 't'), ('PSET', q), ('JPBA',)], lo << 8, b.c.size - 1, 'bank-1 entry: overlay table')
        st, _ = b.place_now([('PUSHF',), ('DI',), ('PSET', e >> 8), ('JP', e & 0xFF)], 0x0E00, 0x0EFF, 'remote fetch: overlay table')
        b.write(self.FETCH, [st & 0xFF], 'overlay fetch via remote fetch', expect=[0xFE8], kind='code')
        b.note(f'overlay table to page {q:02X}; {len(words) - 4} bank-0 words free')
