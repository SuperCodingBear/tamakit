# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
from . import Module


class Sounds(Module):
    title = 'Jingles: edit, add, assign to events (docs/SOUND.md)'
    description = ('Rewrites the sound sequences as data. params: {"jingles": {"fanfare": "C7:4 F7:4 G#7:8"}, '
                   '"events": {"evolve": "fanfare", "game_win": "stock"}, "page": "stock" or "bank1"}. An event '
                   'given a jingle plays it wherever the game plays that event\'s sound (also in added games). '
                   '"page": "bank1" (16 KB builds) moves all sound data to a bank-1 page: room for about 120 more '
                   'words of jingles, and the 128-word stock sound area in bank 0 becomes free for code. Exports '
                   'each jingle\'s offset for the minigame "sound" statement (b.shared["jingles"]).')
    families = ('P1', 'P2')
    params = {'jingles': {}, 'events': {}, 'page': 'stock'}

    def plan(self, b, p):
        from .. import sound as S, isa
        W = b.input('base')
        try:
            jingles = {n: S.parse(t) for n, t in (p.get('jingles') or {}).items()}
            loops = {n: S.loop_point(t) for n, t in (p.get('jingles') or {}).items()}
        except S.SoundError as e: raise ValueError(f'sounds: {e}') from None
        for n in jingles:
            if not str(n).isidentifier(): raise ValueError(f'sounds: jingle name {n!r}: letters, digits, _')
        events = p.get('events') or {}
        sites = S.sites(W); by_event = {v: k for k, v in S.STOCK.items()}
        for ev, j in events.items():
            if ev not in by_event: raise ValueError(f'sounds: unknown event {ev!r}; events: {", ".join(S.STOCK.values())}')
            if j != 'stock' and j not in jingles: raise ValueError(f'sounds: event {ev}: no jingle called {j!r}')
        # the stock layout: silence at 7D-7F, then each event's own block (exclusive, contiguous: checked)
        slots = {}
        order = sorted(by_event.values())
        for i, off in enumerate(order):
            end = order[i + 1] if i + 1 < len(order) else S.AREA[1] + 1
            slots[off] = (off, end - 1)
        for off, (lo, hi) in slots.items():
            got = S.decode(W, off)
            if not got: raise ValueError(f'sounds: the stock jingle at 0x{off:02X} could not be read')
        page = p.get('page', 'stock')
        if page not in ('stock', 'bank1'): raise ValueError('sounds: page is "stock" or "bank1"')
        if page == 'bank1' and b.c.size < 0x2000: raise ValueError('sounds: page "bank1" needs the emulator16 target')
        # sound page contents: offset -> word
        if page == 'stock':
            img = {o: W[0x0E00 | o] for o in range(S.SILENCE, S.AREA[1] + 1)}
            free = []                                           # the stock area is full (one spare word, 0x7F)
            spage = 0x0E
        else:
            mods = [e['use'] for e in b.c.p['modules']]
            # on P1 the game menu's names (0x1880-0x18DF) and letter route (0x18F0) and two eggs' rows are fixed in page 18
            skip = {0x18} if any(m in mods for m in ('game_menu', 'two_eggs', 'p2_two_eggs')) else set()
            spage = next((q for q in range(0x18, 0x20) if q not in skip and all(   # lowest first: bank1_tables uses 1C-1F
                b.c.ledger.state[q << 8 | o] == 'free' for o in range(0x7C, 0x100))), None)
            if spage is None: raise ValueError('sounds: no bank-1 page has 0x7C-0xFF free for the moved sound data')
            img = {o: W[0x0E00 | o] for o in range(S.SILENCE, S.AREA[1] + 1)}
            img[0x7C] = 0xFE8                                   # JPBA: the fetch point in the new page
            free = [o for o in range(0x00, 0x7C) if b.c.ledger.state[spage << 8 | o] == 'free'] + \
                   [o for o in range(0xFD, 0x100) if b.c.ledger.state[spage << 8 | o] == 'free']
        placed = {}                                             # (jingle, end) -> offset
        def place(name, end):
            if (name, end) in placed: return placed[(name, end)]
            n = S.size(jingles[name])
            run = next((free[i] for i in range(len(free)) if free[i:i + n] == list(range(free[i], free[i] + n))), None)
            if run is None:
                raise ValueError(f'sounds: no room for jingle {name!r} ({n} words) in the sound page' +
                                 ('; with "page": "bank1" (16 KB) there is room for about 120 words more' if page == 'stock' else ''))
            for o, w in zip(range(run, run + n), S.encode(jingles[name], run, end, loops[name])): img[o] = w
            del free[free.index(run):free.index(run) + n]
            placed[(name, end)] = run; return run
        kinds = {ev: {k for _, k in sites.get(ev, [])} for ev in by_event}
        for ev, j in events.items():
            if j == 'stock': continue
            off = by_event[ev]; lo, hi = slots[off]
            counted = 'count' in kinds.get(ev, set())
            end = 'loop' if counted else 'stop'
            if S.size(jingles[j]) <= hi - lo + 1 and (j, end) not in placed:     # fits its own slot: in place
                for o in range(lo, hi + 1): img[o] = 0x900 | 0xFF if o < hi else 0x100 | 0x08      # filler (never reached)
                for o, w in zip(range(lo, hi + 1), S.encode(jingles[j], lo, end, loops[j])): img[o] = w
                placed[(j, end)] = lo
                free += [o for o in range(lo + S.size(jingles[j]), hi + 1)]; free.sort()
                b.note(f'{ev}: jingle {j} written in place at 0x{spage:02X}{lo:02X}')
            else:
                at = place(j, end)
                if counted:                                     # point the counted calls straight at it (a stub would use a repeat)
                    for a, k in sites.get(ev, []):
                        b.write(a, [0x800 | at], f'sound event {ev}: jingle {j}', expect=[W[a]])
                # anyone else playing this event's offset (games, other modules): 1-tick rest, then the new jingle
                stub = [0x900, 0x908, 0x100 | at]
                for o in range(lo, hi + 1): img[o] = (stub + [0x9FF] * 20)[o - lo]
                free += list(range(lo + 3, hi + 1)); free.sort()
                b.note(f'{ev}: jingle {j} at 0x{spage:02X}{at:02X} (the stock offset 0x{lo:02X} leads there)')
        for name in jingles:                                     # the rest (for games: ["sound", name])
            if not any(k[0] == name for k in placed):
                at = place(name, 'stop'); b.note(f'jingle {name} at 0x{spage:02X}{at:02X} (for games: ["sound", "{name}"])')
        b.shared['jingles'] = {n: at for (n, e), at in placed.items() if e == 'stop' or (n, 'stop') not in placed}
        b.shared['sound_page'] = spage
        # write the page
        changed = {o: w for o, w in img.items() if spage != 0x0E or w != W[0x0E00 | o]}
        if page == 'bank1':
            for o, w in sorted(img.items()): b.write(spage << 8 | o, [w], 'sound fetch (JPBA)' if o == 0x7C else 'sound data (moved to bank 1)', kind='code' if o == 0x7C else 'data')
            fetch = S.fetch_site(W)
            # the sequencer's PSET 0E; CALL 7C -> a bank-0 door into the page's JPBA, back by POP F; RET
            b.block('SndDoor', [('label', 'SndDoor'), ('PUSHF',), ('DI',), ('JP', 'SndEntry')], bank=0)
            b.block('SndBack', [('label', 'SndBack'), ('POPF',), ('RET',)], bank=0)
            b.block('SndEntry', [('label', 'SndEntry'), ('CALL', spage << 8 | 0x7C), ('JP', 'SndBack')], bank=1)
            b.write(fetch, [('CALLFAR', 'SndDoor')], 'sound sequencer: fetch from the moved sound page', expect=[W[fetch], W[fetch + 1]])
            b.release(0x0E00 | S.SILENCE, 0x0E00 | S.AREA[1], 'stock sound data moved to bank 1')
            b.note(f'sound data moved to page {spage:02X}; 0x0E7D-0x0EFC (128 words) free for code')
        else:
            for o, w in sorted(changed.items()): b.write(0x0E00 | o, [w], 'sound data', kind='data', expect=[W[0x0E00 | o]])
        used = sum(1 for o in img if o not in free)
        b.note(f'sound page {spage:02X}: {len(free)} words free')
