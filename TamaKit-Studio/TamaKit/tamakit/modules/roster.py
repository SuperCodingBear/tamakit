from . import Module
from . import _legacy
from ..compiler import prog_kind
from .sprites import LAYOUT as SLAYOUT

FAMILY = {   # per family: the pose-list lookup singles (JPBA in pages 0C–0F), the settings code
    'P1': dict(single_top=0x0C79, single_bot=0x0D7D, single_cs=0x0ABD, set_add=0x0DD8),
    'P2': dict(single_top=0x0C76, single_bot=0x0D7A, single_cs=0x0ABD, set_add=0x0DD5),
}
NEW = (0xC, 0xD, 0xE, 0xF)


def _settings_block(rec):
    from .. import tables as T
    n = [0] * 26
    for nm, off, cnt, kind in T.FIELDS:
        v = rec[nm]
        if kind == 'bcd': v = int(str(v), 16)
        if not 0 <= v < 16 ** cnt: raise ValueError(f'roster: settings {nm} = {rec[nm]} does not fit')
        for k in range(cnt): n[off + k] = v >> 4 * k & 0xF
    return T.run_words([n[2 * j] | n[2 * j + 1] << 4 for j in range(13)])


class Roster(Module):
    title = 'Roster: characters C through F'
    description = ('Up to four new characters beyond the stock 12 (16 KB, after bank1_tables or p2_two_eggs): their poses, settings, '
                   'poses by state and moves by state. They appear where the evolution table sends the pet (tables module, '
                   'before it). params: {"characters": {"C": {"name": "...", "copy_of": 7, "frames": [16 x 16 poses] or '
                   '"image": "sheet.png" (with "poses" when there is no copy_of), "settings": {...}, "char_state": [16 cells], '
                   '"behaviour": [16 cells]}, "D": {...}}}; copy_of fills whatever is not given from a stock character. '
                   'Put it last: it fits around the other modules in the second half. With two eggs both eggs share the new '
                   'characters unless egg_b_characters supplies a second definition for a slot (docs/TWINS.md).')
    families = ('P1', 'P2')
    params = {'characters': {}, 'per_egg': {}, 'egg_b_characters': {}}   # per_egg (two eggs): {"B": {"C": "D"}} = where the evolution table gives C, egg B gets D
    requires = ()          # bank1_tables, or p2_two_eggs (which moves the tables itself): checked in plan
    amends = ('bank1_tables', 'game_menu', 'two_eggs', 'p2_two_eggs')

    def plan(self, b, p):
        from .. import sprites as S, tables as T, isa
        mods = [e['use'] for e in b.c.p['modules']]
        if b.c.size < 0x2000: raise ValueError('roster needs the emulator16 target (16 KB)')
        mover = 'p2_two_eggs' if 'p2_two_eggs' in mods else 'bank1_tables'
        if mover not in mods or mods.index(mover) > mods.index(self.id):
            raise ValueError(f'roster needs {mover} before it (the tables must be in the second half)')
        if 'two_eggs' in mods and mods.index('two_eggs') > mods.index(self.id): raise ValueError('put two_eggs before roster')
        EB = b.input('egg_b') if ('two_eggs' in mods or 'p2_two_eggs' in mods) else None    # the second egg's ROM
        if 'sprites' in mods and mods.index('sprites') > mods.index(self.id): raise ValueError('put sprites before roster')
        chars = {int(k, 16): v for k, v in p['characters'].items()}
        if not chars: raise ValueError('roster: give at least one new character (C through F)')
        bad = [f'{k:X}' for k in chars if k not in NEW]
        if bad: raise ValueError(f'roster: new characters are C through F (12 to 15), not {", ".join(bad)}')
        # Retain the original C/D layout for existing projects and placement locks.
        ids = NEW[:max(2, max(chars)-11)]
        K = FAMILY[b.family]; asm = lambda prog, org: isa.assemble(prog, org)[0]
        CP = _legacy.get('combo_p2' if b.family == 'P2' else 'combo_p1'); CP1 = _legacy.get('combo_p1')
        # the ROM as the earlier modules left it, with the moved tables read back from their new pages
        V = list(b.c.out)
        for lo, hi, dst in CP.TABLES.values():
            for a in range(lo, hi + 1): V[a] = b.c.out[dst << 8 | a & 0xFF]
        V[K['single_top']] = V[K['single_bot']] = 0xFE8                  # the lookups as they were (JPBA), for the decoders
        ps0 = S.poses(V); st0 = T.CODECS['settings'].decode(V)['characters']
        cs_page, bh_page = CP.TABLES[0x0A][2], CP.TABLES[0x0B][2]
        # ---- the new characters' data (copy_of fills the gaps)
        data = {}
        # Compiler-only keys 1C..1F distinguish B records. The ROM still uses C..F.
        variants = {int(k, 16): v for k, v in (p.get('egg_b_characters') or {}).items()}
        if variants and EB is None and not b.shared.get('eggs'):
            raise ValueError('roster: egg_b_characters needs an egg selector before roster')
        if variants.keys() - chars.keys():
            raise ValueError('roster: define each egg B slot in characters first')
        specs = dict(chars)
        for c, spec in variants.items():
            specs[c+16] = spec
        for c, spec in specs.items():
            src = spec.get('copy_of')
            if src is not None and not 0 <= src <= 11: raise ValueError(f'roster: copy_of is a stock character 0-11')
            unknown = set(spec) - {'name', 'frames', 'image', 'poses', 'settings', 'char_state', 'behaviour', 'copy_of'} - set(SLAYOUT)
            if unknown: raise ValueError(f'roster: character {c:X}: unknown setting(s) {", ".join(sorted(unknown))}')
            if src is not None and not isinstance(src, int): raise ValueError('roster: copy_of is a character number 0-11')
            if 'image' in spec:                         # a picture laid out like `sprites export` writes
                import os
                n = spec.get('poses') or (len(ps0[src]) if src is not None else None)
                if not n: raise ValueError(f'roster: character {c:X}: with "image", give "poses" (how many) or "copy_of"')
                path = spec['image'] if os.path.isabs(spec['image']) else os.path.join(b.c.project_dir, spec['image'])
                try: fr = S.load_frames(path, n, **{x: spec[x] for x in SLAYOUT if x in spec})
                except (S.SpriteError, OSError) as e: raise ValueError(f'roster: character {c:X}: {e}') from None
            else: fr = spec.get('frames') or ([S.frame(V, t, bb) for t, bb in ps0[src]] if src is not None else None)
            if not fr: raise ValueError(f'roster: character {c:X} needs "frames" or "image" (or "copy_of")')
            if not 1 <= len(fr) <= 16 or any(len(f) != 16 or any(len(r) != 16 or set(r) - set('#.') for r in f) for f in fr):
                raise ValueError(f'roster: character {c:X}: 1-16 poses, each 16 rows of 16 "#" or "."')
            rec = spec.get('settings')
            if rec is None:
                if src is None: raise ValueError(f'roster: character {c:X} needs "settings" (or "copy_of")')
                r = st0[src]; rec = st0[r['same_as']] if 'same_as' in r else r
            rec = {k: v for k, v in rec.items() if k not in ('character', 'same_as')}
            # states go up to A (docs/ROM_NOTES.md): cells B-F are never read; copies leave them 00 (the stock row 11 has other data there)
            cells = lambda name: spec.get(name) or ([f'{V[(0x0A00 if name == "char_state" else 0x0B00) + 16 * src + s] & 0xFF:02X}' if s <= 0xA else '00' for s in range(16)] if src is not None else None)
            cs, bh = cells('char_state'), cells('behaviour')
            if not cs or not bh or len(cs) != 16 or len(bh) != 16: raise ValueError(f'roster: character {c:X} needs 16 "char_state" and 16 "behaviour" cells (or "copy_of")')
            for cell in cs[:0xB]:
                if int(cell, 16) & 0xF >= len(fr) or int(cell, 16) >> 4 >= len(fr):
                    raise ValueError(f'roster: character {c:X}: char_state cell {cell} names a pose it does not have ({len(fr)} poses)')
            data[c] = dict(frames=fr, settings=rec, cs=cs, bh=bh, name=spec.get('name', f'NEW{(c & 15) - 11}'))
        # Names are editor metadata. A renamed or untouched copy needs no ROM
        # selector, extra row, or change to an existing placement.
        identical = {c for c in variants if all(data[c][field] == data[c+16][field]
                                                for field in ('settings', 'frames', 'cs', 'bh'))}
        for c in identical:
            del data[c+16], variants[c]
        b.shared['roster'] = {c: d['name'] for c, d in data.items() if c in chars}
        BK = CP1.BK
        END = b.c.size
        # rows held for modules that are not coming after this one (two eggs keeps rows for games a project may not have)
        later = set(mods[mods.index(self.id) + 1:]); L_ = b.c.ledger
        for a_ in range(0x1800, END):
            if L_.state[a_] == 'held' and L_.owner[a_] not in later: L_.state[a_] = 'free'; L_.owner[a_] = None; L_.why[a_] = ''
        # Picture runners are fixed before the linker marks them in the ledger.
        claimed = set(getattr(b.c, '_minigame_bank1', ()))
        free = lambda a: b.c.ledger.state[a] == 'free' and a not in claimed

        # Room: the second half for what bank-1 code reaches (tiles, settings, the router); bank 0 (the moved tables
        # left most of pages 09-0D free) for the per-state rows and pose lists, which bank-0 tests reach directly.
        # bank 0 only while blocks other modules still have to place there keep plenty of slack (they need long runs)
        pend0 = sum(blk.estimate() for blk in b.c.blocks if blk.at is None and blk.bounds(END)[1] < 0x1000)
        def small(prog, why, kind=None, bank0=False):     # best fit: the smallest free run that holds it
            n = sum(1 for ln in prog if ln[0] != 'label')
            if bank0 and not LOW: bank0 = False
            runs = []
            for lo_, hi_ in ([(0x0200, 0x1000)] if bank0 else [(0x1800, END)]):
                s0 = None
                for a in range(lo_, hi_ + 1):
                    f = a < hi_ and free(a) and (s0 is None or a >> 8 == s0 >> 8)
                    if f and s0 is None: s0 = a
                    elif not f and s0 is not None:
                        runs.append((s0, a - 1)); s0 = a if a < hi_ and free(a) else None
            fit = sorted((e - s + 1, s) for s, e in runs if e - s + 1 >= n)
            if not fit: raise ValueError(f'roster: no free run of {n} words left in {"bank 0" if bank0 else "the second half"} for the {why}')
            at = fit[0][1]; words = asm(prog, at); b.write(at, words, why, kind=kind or prog_kind(prog)); return at

        def remote(page_bank1, why, addb=0):              # a bank-1 entry into page_bank1 (returns through the door);
            shift = [('ADDI', 'B', addb & 0xF)] if addb & 0xF else []   # addb moves the table: B:A + 16 x addb (flags: the door restores them)
            return small([('CALL', 't'), ('PSET', BK >> 8), ('JP', BK & 0xFF), ('label', 't')] + shift + [('PSET', page_bank1), ('JPBA',)],
                         f'bank-1 entry into page {page_bank1:02X} ({why})')

        def small_bank0(prog, why):
            at, _ = b.place_now(prog, 0x0100, 0x0FFF, why); return at

        # Where the per-state rows and pose lists go: bank 0 when it has room to spare after the blocks still to be placed
        # there (two eggs on P2 leaves bank 0 roomy and the second half full), else the second half.
        import os as _os; _dbg = _os.environ.get('ROSTER_DEBUG')
        # In compact projects, protect fixed-page returns before flexible
        # blocks. Otherwise a helper can consume P2's only HI-LO return slot
        # in this simulation and push all character readers into bank 1.
        def priority(block):
            return int((len(ids) > 2 or bool(b.c.p.get('compact_games'))) and block.within is None)
        def bank0_fits(pieces):                           # would the blocks still to be placed in bank 0 fit after these pieces?
            runs = []                                     # (page, start, length) of free bank-0 runs
            for pg_ in range(0x02, 0x10):
                s0 = None
                for o in range(257):
                    f = o < 256 and free(pg_ << 8 | o)
                    if f and s0 is None: s0 = o
                    elif not f and s0 is not None: runs.append([pg_, s0, o - s0]); s0 = None
            def take(n, lo=0, hi=0x0FFF, best=True):
                cand = [r for r in runs if r[2] >= n and lo <= (r[0] << 8 | r[1]) and (r[0] << 8 | r[1]) + n - 1 <= hi]
                if not cand: return False
                r = min(cand, key=lambda r: r[2]) if best else cand[0]
                r[1] += n; r[2] -= n; return True
            # as the module goes on: room is kept for the blocks still to come first (tightest fit), then its own pieces
            for blk in sorted((x for x in b.c.blocks if x.at is None and x.bounds(END)[1] < 0x1000), key=lambda x: (priority(x), -x.estimate())):
                lo_, hi_ = blk.bounds(END)
                if not take(blk.estimate(), lo_, hi_):
                    if _dbg: print('roster bank0 sim: no room for', blk.key, blk.estimate(), hex(lo_), hex(hi_))
                    return False
            for n in sorted(pieces, reverse=True):
                if not take(n):
                    if _dbg: print('roster bank0 sim: no room for a piece of', n)
                    return False
            return True
        def egg_test():
            # Preserve A (pose or state index). POP A leaves comparison flags intact.
            return [('PUSH', 'A'), ('LDM', 'A', 0xA), ('CPI', 'A', 2), ('POP', 'A')]
        nch = len(data); nfr = sum(len(d['frames']) for d in data.values())
        shared = {key for key in ('cs', 'bh') if len(ids) > 2 and len({tuple(d[key]) for d in data.values()}) == 1}
        readers = [1 if key in shared else nch for key in ('cs', 'bh')]
        if variants:
            readers = [len({tuple(d[key]) for d in data.values()}) for key in ('cs', 'bh')]
        LOW = bank0_fits([16] * sum(readers) + [len(ids) + nfr] * 2 + [3 + 12 * n for n in readers] + [18] * 2 + ([34, 34, 24, 24] if variants else [24] * 4))
        import os as _os
        if _os.environ.get('ROSTER_DEBUG'): print('roster LOW', LOW)
        def via_door(at, tag):                            # read the table with interrupts off, back through the door (POPF; RET)
            if not LOW: return [('PSET', at >> 8), ('JPBA',)]           # (inside a bank-1 entry, which has the door call)
            return [('CALL', f'tt{tag}'), ('PSET', BK >> 8), ('JP', BK & 0xFF), ('label', f'tt{tag}'), ('PSET', at >> 8), ('JPBA',)]
        def reader(prog, why):                            # the 'mine' code for a bank-0 test: inline (LOW), or a jump to a bank-1 entry
            if LOW:                                       # bank-0 code anywhere in bank 0 (interrupts are off: DI before it)
                m = small(prog, f'{why}: reader', kind='code', bank0=True); return [('PSET', m >> 8), ('JP', m & 0xFF)]
            e = small([('CALL', 't'), ('PSET', BK >> 8), ('JP', BK & 0xFF), ('label', 't')] + prog, f'{why}: entry')
            return [('PSET', e >> 8), ('JP', e & 0xFF)]

        def stock_path(single):                           # the stock remote fetch a single leads to: its bank-0 stub (PUSHF; DI;
            isa = __import__('tamakit.isa', fromlist=['x'])   # PSET; JP) and the bank-1 entry it enters (whatever that entry does)
            o = single & 0xFF00 | b.out[single] & 0xFF
            ins = [isa.decode(b.out[o + i]) for i in range(4)]
            if [x[0] for x in ins] not in (['PUSHF', 'DI', 'PSET', 'JP'], ['PUSHF', 'RST', 'PSET', 'JP']): raise ValueError(f'roster: 0x{o:04X} is not the remote fetch of the lookup at 0x{single:04X}')
            return o, ins[2][1] << 8 | ins[3][1]
        def prefilter(at, mine, test, why, site=False):
            """bank 0: this lookup's own cases run `mine` (interrupts off; it reads its table and leaves by the door), the rest go
            where they went before. `at` is a single (one in-page JP) or, with site, a two-word PSET; JP"""
            if site:
                w0, w1 = b.out[at], b.out[at + 1]
                if w0 & 0xFE0 != 0xE40 or w1 >> 8 != 0: raise ValueError(f'roster: the {why} lookup at 0x{at:04X} is not PSET; JP (expected bank1_tables / two eggs)')
                page0, old = w0 & 0x1F, w1 & 0xFF
            else:
                w = b.out[at]
                if w >> 8 != 0: raise ValueError(f'roster: the {why} lookup at 0x{at:04X} is not a jump (expected bank1_tables / two eggs)')
                page0, old = at >> 8, w & 0xFF
            prog = [('PUSHF',)] + test + [('label', 'back'), ('POPF',)] + ([('PSET', page0)] if site else []) + [('JP', old), ('label', 'mine'), ('DI',)] + mine
            n = sum(1 for ln in prog if ln[0] != 'label'); runs = []
            for pg_ in ([page0] if not site else list(range(0x02, 0x10))):   # a site can jump to a test in any bank-0 page
                s0 = None
                for o in range(257):                      # the tightest run (the long ones are for other blocks)
                    f = o < 256 and b.c.ledger.state[pg_ << 8 | o] == 'free' and (pg_ << 8 | o in test_room or (pg_ << 8 | o) not in claimed)
                    if f and s0 is None: s0 = o
                    elif not f and s0 is not None: runs.append((o - s0, pg_ << 8 | s0)); s0 = None
            fit = sorted(r for r in runs if r[0] >= n)
            if not fit: raise ValueError(f'roster: no room for the {why} test ({n} words) in ' + (f'page {page0:02X}' if not site else 'bank 0'))
            st = fit[0][1]
            b.write(st, asm(prog, st), f'{why}: extra characters or as before', kind='code')
            if site: b.write(at, [0xE40 | st >> 8, st & 0xFF], f'{why} lookup: extra characters or as before', expect=[w0, w1])
            else: b.write(at, [st & 0xFF], f'{why} lookup: extra characters or as before', expect=[w])

        def pick_run(n):                                  # (page, start): a 16-aligned free run of n words, the tightest one
            best_ = None
            for q in range(0x18, END >> 8):
                for st_ in range(0, 257 - n, 16):
                    if all(free(q << 8 | o) for o in range(st_, st_ + n)):
                        e = st_ + n
                        while e < 256 and free(q << 8 | e): e += 1
                        k = (e - st_, q, st_)
                        if best_ is None or k < best_: best_ = k
            if best_ is None: raise ValueError(f'roster: no second-half page has {n} free words in a row (room taken by other modules)')
            return best_[1], best_[2]

        def pick_page(offs, avoid=()):
            for q in range(0x18, END >> 8):
                if q not in avoid and all(free(q << 8 | o) for o in offs): return q
            raise ValueError(f'roster: no second-half page has the {len(offs)} words it needs free (room taken by other modules)')

        def claim(q, offs): claimed.update(q << 8 | o for o in offs)

        # the bank-0 tests in front of the lookups must sit in the lookups' own pages: keep 32 words in each
        test_room = set()
        def keep16(pg):
            runs, s0 = [], None
            for o in range(257):
                f = o < 256 and free(pg << 8 | o)
                if f and s0 is None: s0 = o
                elif not f and s0 is not None: runs.append((o - s0, s0)); s0 = None
            fit = sorted(r for r in runs if r[0] >= 32) or sorted(runs, reverse=True)[:1]
            if fit: test_room.update(pg << 8 | o for o in range(fit[0][1], fit[0][1] + min(32, fit[0][0]))); claimed.update(test_room)
        for pg in {K['single_cs'] >> 8, K['single_top'] >> 8, K['single_bot'] >> 8}: keep16(pg)

        # earlier modules' blocks are placed after every module has planned: keep room for each (tightest fit in its bounds)
        for blk in sorted(b.c.blocks, key=priority):
            if blk.at is not None: continue
            lo, hi = blk.bounds(END); n = blk.estimate(); fit = None
            a = lo
            while a <= hi:
                if not free(a): a += 1; continue
                e = a
                while e + 1 <= hi and free(e + 1) and (e + 1) >> 8 == a >> 8: e += 1
                if e - a + 1 >= n and (fit is None or e - a < fit[1] - fit[0]): fit = (a, e)
                a = e + 1
            if fit: claimed.update(range(fit[0], fit[0] + n))

        # ---- plan the pieces that need fixed offsets, before any small piece takes room
        # tiles: page indexes 0 and (when needed) 1 are read from pages of their own while the pet is an extra character.
        # A slot there keeps its stock tile when a new frame shares it; free slots take new tiles. Index 0 slots 0-2
        # hold the page entries (the fetch's B:A = 4 x page index lands there).
        tiles_now = {t: S.tile_cols(V, t) for t in S.usage(V) if 0x03 <= t <= 0x4F}
        if EB is not None:                                # two eggs: share only tiles both eggs draw the same
            tiles_now = {t: cc for t, cc in tiles_now.items() if S.tile_cols(EB, t) == cc}
        def half(f, top): return [sum(1 << y for y in range(8) if f[y + (0 if top else 8)][x] == '#') for x in range(16)]
        halves = []
        for d in data.values():
            for f in d['frames']:
                for top in (True, False):
                    cols = half(f, top)
                    if any(cols) and cols not in halves and cols[::-1] not in halves: halves.append(cols)
        share = {}
        for cols in halves:
            hit = next(((t, m) for t, cc in tiles_now.items() for m in (0, 0x80) if (cc if not m else cc[::-1]) == cols), None)
            if hit: share[tuple(cols)] = hit
        new = [cols for cols in halves if tuple(cols) not in share]
        slot = lambda t: [(t & 0xF) << 4 | k for k in range(16)]
        def best(ix, fixed, avoid=()):                    # the page where the fixed words fit and most other slots are free
            span = range(max(0x03, 16 * ix), 16 * ix + 16)
            need = [o for t in kept if t in span for o in slot(t)] + list(fixed)
            top_ = None
            for q in range(0x18, END >> 8):
                if q in avoid or not all(free(q << 8 | o) for o in need): continue
                open_ = [t for t in span if t not in kept and all(free(q << 8 | o) for o in slot(t))]
                if top_ is None or len(open_) > len(top_[1]): top_ = (q, open_)
            if top_ is None: raise ValueError('roster: no second-half page left for the new characters\' tiles (room taken by other modules)')
            return top_
        kept = {t for t, m in share.values()}            # stock tiles of remapped page indexes are copied into their slots
        pages, room, used_ix = {}, [], []
        while len(new) > len(room):          # page indexes 0-4 (tiles 03-4F), the roomiest first, as many as needed
            opts = []
            for ix in range(5):
                if ix in pages: continue
                try: q, open_ = best(ix, (), avoid=tuple(pages.values())); opts.append((len(open_), -ix, ix, q, open_))
                except ValueError: pass
            if not opts: break
            _, _, ix, q, open_ = max(opts)
            pages[ix] = q; room += open_
        if len(new) > len(room):
            raise ValueError(f'roster: the new characters need {len(new)} new tiles; there is room for {len(room)} here '
                             f'(halves that repeat, mirror, or match a stock tile need none; {sum(1 for x in range(0x1800, END) if free(x))} words are free in the second half). '
                             f'Reuse more halves, or leave out a module that takes second-half room (a game, the second egg).')
        two = len(pages) > 1
        kept = {t for t in kept if t >> 4 in pages}
        share = {k: v for k, v in share.items() if v[0] >> 4 not in pages or v[0] in kept}
        placed = dict(zip(room, new))
        for t in set(placed) | {t for t in kept if t >> 4 in pages}: claim(pages[t >> 4], slot(t))
        where = {tuple(cc): (t, 0) for t, cc in placed.items()}; where.update(share)
        def code_for(cols):
            if not any(cols): return 0x7F
            if tuple(cols) in where: t, m = where[tuple(cols)]
            else: t, m = where[tuple(cols[::-1])]; m ^= 0x80
            return (t - 3) | m
        codes = {c: [(code_for(half(f, True)), code_for(half(f, False))) for f in d['frames']] for c, d in data.items()}
        # Expose actual remapped addresses, including stock copies paid for by C/D.
        art_codes = dict(codes)
        art_codes.update({c+16: codes[c] for c in identical})
        b.c.roster_art = dict(codes=art_codes, pages=pages, new=set(placed), copies=kept)
        # the animation table (stock offsets C0-E7) and the new characters' pose lists: small tables at 16-word boundaries
        for t in range(0x03, 0x50):
            if t >> 4 not in pages: continue
            cols = placed.get(t, tiles_now.get(t) if t in kept else None)
            if cols is None: continue
            b.write(pages[t >> 4] << 8 | (t & 0xF) << 4, [0x900 | x for x in cols[:15]] + [0x100 | cols[15]],
                    f'extra characters tile {t:02X} ({"new" if t in placed else "stock copy"}), page index {t >> 4}')


        # ---- 1. per-state rows: poses by state (single 0x0ABD) and moves by state (site 0x0484), B:A = 16 x character + state.
        # Rows 12-13 of the moved tables hold the animation table and (with two eggs) the page table, so the new
        # characters' rows live in a small table of their own; a bank-0 test sends only extra characters there.
        seen_rows = {}
        def table_entry(key, why):                          # each character's 16 cells anywhere in bank 0: B:A = row + state
            if variants:
                # One tail per distinct row, even when only a few slots differ.
                labels, jumps, bodies, labels_of_rows = {}, [], [], set()
                for c in sorted(data):
                    cells = tuple(data[c][key])
                    if cells not in seen_rows:
                        seen_rows[cells] = small([('WORD', T.retd(int(x, 16))) for x in cells], why, kind='data', bank0=LOW)
                    at = seen_rows[cells]
                    labels[c] = f'r{at:X}'
                    if labels[c] in labels_of_rows: continue
                    labels_of_rows.add(labels[c])
                    bodies += [('label', labels[c]), ('ADDI', 'A', at & 15), ('LDI', 'B', (at >> 4) & 15),
                               ('ADCI', 'B', 0)] + via_door(at, labels[c])
                def route(delta):
                    rows = {c: labels.get(c+delta, labels[c]) for c in chars}
                    default = max(rows.values(), key=list(rows.values()).count)
                    return [op for c, lab in rows.items() if lab != default
                            for op in [('CPI', 'B', c), ('JPZ', lab)]] + [('JP', default)]
                a, other = route(0), route(16)
                if a != other:
                    jumps = egg_test() + [('JPZ', 'eggB')] + a + [('label', 'eggB')]
                jumps += other
                if jumps[-1][1] == bodies[0][1]: jumps.pop()
                return reader(jumps + bodies, why)
            prog = []
            tails = []
            # The prefilter already established a custom ID. When all use one
            # row, jump there directly. Keep legacy C/D placement unchanged.
            for c in sorted(data):
                cells = tuple(data[c][key])
                if cells not in seen_rows:                  # characters with the same cells share one row
                    seen_rows[cells] = small([('WORD', T.retd(int(x, 16))) for x in cells], f'{why}, character {c:X}', kind='data', bank0=LOW)
                at = seen_rows[cells]
                prog += [('CPI', 'B', c), ('JPZ', f'c{c:X}')]
                tails = [('label', f'c{c:X}'), ('ADDI', 'A', at & 0xF), ('LDI', 'B', at >> 4 & 0xF), ('ADCI', 'B', 0)] + via_door(at, f'{c:X}') + tails   # the last character's first: it needs no test
                if key in shared: break
            return reader(prog[:-2] + tails, why)          # the last character needs no test
        prefilter(K['single_cs'], table_entry('cs', 'poses by state'), [('CPI', 'B', 0xC), ('JPNC', 'mine')], 'poses by state')
        prefilter(0x0484, table_entry('bh', 'moves by state'), [('CPI', 'B', 0xC), ('JPNC', 'mine')], 'moves by state', site=True)

        # ---- 2. settings: entries C-F in page 15 (block 0 behind a trampoline at 0x15FE)
        blk0 = list(b.out[0x1564:0x1571])
        b0 = small([('WORD', w) for w in blk0], 'settings block 0 (egg / baby), moved')
        b.write(0x15FE, [0xE40 | b0 >> 8, b0 & 0xFF], 'settings: trampoline to block 0', expect=_Hook(2, "5e7d07579be646e6488bcfc117b994d30918181552bfb95ab77a47556fb4d077"), kind='code')
        for c in range(12):
            if b.out[0x1558 + c] == 0x064: b.write(0x1558 + c, [0x0FE], f'settings entry {c}: block 0 via the trampoline', expect=_Hook(1, "d070dc5b8da9aea7dc0f5ad4c29d89965200059c9a0ceca3abd5da2492dcb71d"))
        new_entries, tramp = [], []
        for k, c in enumerate(ids):
            if c in data:
                blk = tuple(_settings_block(data[c]['settings']))
                if blk not in seen_rows: seen_rows[blk] = small([('WORD', w) for w in blk], f'settings block, character {c:X}')
                bc = seen_rows[blk]
                if c in variants:
                    other = tuple(_settings_block(data[c+16]['settings']))
                    if other not in seen_rows:
                        seen_rows[other] = small([('WORD', w) for w in other], f'egg B settings {c:X}')
                    dest = seen_rows[other]
                    if dest != bc:
                        bc = small(egg_test() + [('PSET', dest >> 8), ('JPZ', dest & 255),
                                                 ('PSET', bc >> 8), ('JP', bc & 255)], f'settings selector {c:X}')
                tramp += [0xE40 | bc >> 8, bc & 0xFF]; new_entries.append(0x064 + len(ids) + 2 * k)
            else: tramp += [0xFFF, 0xFFF]; new_entries.append(0x0FE)     # a missing one reads block 0
        b.write(0x1564, new_entries + tramp + [0xFFF] * (13 - len(ids) - len(tramp)), 'extra settings entries and their trampolines', expect=blk0)
        # two eggs on P2: egg B reads its own copy of page 15 row 6 (P2-B's entries 9-10 differ); the same entries there
        alt = b.shared.get('p2_egg_b_rows', {}).get(0x15, {}).get(6)
        if alt:
            q, r = alt; a0 = q << 8 | r << 4 | 4
            b.write(a0, new_entries + tramp, 'extra settings entries for egg B (its copy of page 15 row 6)', expect=list(b.out[a0:a0 + len(new_entries) + len(tramp)]))
        for (pg, rows) in b.shared.get('p2_egg_b_rows', {}).items():
            if pg == 0x15 and set(rows) & {5, 0xF}: raise ValueError('roster: egg B has its own settings index rows; not supported')

        # ---- 3. pose lists: one JPBA used twice: B:A = character (index: RETD the list's offset), then B:A = offset + pose.
        # The stock tables stay; extra characters get a small table that answers B:A = 0C–0F (index) and 80 and up
        # (their lists; the stock tables end below 80).
        for which, single in (('top', K['single_top']), ('bottom', K['single_bot'])):
            lists = {c: tuple(T.retd(cd[0 if which == 'top' else 1]) for cd in pairs) for c, pairs in codes.items()}
            split = any(lists[c] != lists[c+16] for c in variants)
            index = list(ids) + ([c+16 for c in ids] if split else [])
            offsets, body, words = {}, [], []
            for c in index:
                seq = lists.get(c, lists.get(c & 15, next(iter(lists.values()))))
                if not variants or seq not in offsets:
                    if not variants and c not in chars:
                        words.append(T.retd(0x80 + len(ids)))
                        continue
                    offsets[seq] = 0x80 + len(index) + len(body)
                    body.extend(seq)
                words.append(T.retd(offsets[seq]))
            if len(index) + len(body) > 128:
                raise ValueError(f'roster: {which} pose lists exceed the 128 available offsets. Share more halves or reduce poses.')
            words += body
            select = egg_test() + [('JPNZ', 'poseA'), ('ADDI', 'A', len(ids)), ('label', 'poseA')] if split else []
            at = small([('WORD', w) for w in words], f'pose lists ({which}), extra characters', kind='data', bank0=LOW)
            d = ((at & 0xFF) - 0x80) & 0xFF
            # 0C–0F are also the egg's own list (the stock lists start right after the 12 index entries): they are the
            # new characters' index only while the pet is an extra character (M5D); otherwise read the stock table
            so, se = stock_path(single)
            mine = [('CPI', 'B', 0), ('JPNZ', 'n'),
                    ('PUSH', 'A'), ('PUSHXP',), ('PUSHXH',), ('PUSHXL',), ('LDI', 'A', 0), ('LDXP', 'A'), ('LDX', 0x5D), ('LD', 'A', 'MX'),
                    ('POPXL',), ('POPXH',), ('POPXP',), ('CPI', 'A', 0xC), ('POP', 'A'), ('JPC', 'stk'),
                    ('ADDI', 'A', 4)] + select + [('LDI', 'B', 8), ('label', 'n'),
                    ('ADDI', 'A', d & 0xF), ('ADCI', 'B', d >> 4)] + via_door(at, 'L') + [('label', 'stk')] + ([('POPF',), ('PSET', so >> 8), ('JP', so & 0xFF)] if LOW else [('INCSP',)] * 3 + [('PSET', se >> 8), ('JP', se & 0xFF)])   # the stock fetch as before: bank 0 undoes our PUSHF; bank 1 drops our entry's return
            mine = reader(mine, f'pose lists {which}')
            prefilter(single, mine, [('CPI', 'B', 0), ('JPZ', 'idx'), ('CPI', 'B', 8), ('JPNC', 'mine'), ('JP', 'back'),
                                        ('label', 'idx'), ('CPI', 'A', 0xC), ('JPNC', 'mine')], f'pose list ({which})')

        # ---- 4. the router: tile page indexes 0-1 from the pages above while the pet is an extra character
        # the draw stub as earlier modules left it (stock JPBA, the game menu's letter route, two eggs' page table) runs
        # unchanged after the router, moved: a JPBA with no PSET before it read page 10 there, so it gets one
        if pages:                                         # no new tiles: the draw stub stays as it is
            orig = []
            for k in range(16):
                w = b.out[0x1023 + k]; orig.append(w)
                if w == 0xFE8: break
            else: raise ValueError('roster: the draw stub at 0x1023 has no end (JPBA) in 16 words')
            moved = []
            for i, w in enumerate(orig):
                prev_pset = i > 0 and orig[i - 1] & 0xFE0 == 0xE40
                if w == 0xFE8 and not prev_pset: moved.append(('WORD', 0xE50))     # PSET 0x10
                if w >> 8 in (0x0, 0x2, 0x3, 0x4, 0x6, 0x7) and w >> 4 != 0xE4 and not prev_pset:
                    raise ValueError(f'roster: the draw stub has a jump at 0x{0x1023 + i:04X} that only works in place')
                moved.append(('WORD', w))
            # in small pieces, so they fit the gaps: the stock path, one jump per remapped page, the test
            stockp = small([('POPA',)] + moved, 'draw stub as it was (behind the roster router)', kind='code')
            pg = {ix: small([('POPA',), ('LDM', 'A', 0), ('LDM', 'B', 1), ('PSET', q), ('JPBA',)], f'router: tile page index {ix}')
                  for ix, q in sorted(pages.items())}
            router = [('PUSHA',), ('PUSHXP',), ('PUSHXH',), ('PUSHXL',), ('LDI', 'A', 0), ('LDXP', 'A'), ('LDX', 0x5D), ('LD', 'A', 'MX'),
                      ('POPXL',), ('POPXH',), ('POPXP',), ('CPI', 'A', 0xC), ('JPC', 'stock')]
            if len(ids) < 4:
                router += [('CPI', 'A', 12+len(ids)), ('JPNC', 'stock')]
            router.append(('LDM', 'A', 2))
            for ix, a_ in pg.items(): router += [('CPI', 'A', ix), ('PSET', a_ >> 8), ('JPZ', a_ & 0xFF)]
            router += [('label', 'stock'), ('PSET', stockp >> 8), ('JP', stockp & 0xFF)]
            rr = small(router, 'graphics fetch router (extra characters tiles)', kind='code')
            if len(orig) > 2: b.release(0x1025, 0x1023 + len(orig) - 1, 'draw stub moved behind the router', moved=True)
            b.write(0x1023, [0xE40 | rr >> 8, rr & 0xFF], 'draw stub: to the router', expect=orig[:2] if len(orig) > 1 else orig + [0xFFF], kind='code')
        # ---- 5. per egg: after the stock evolution choice, before the character loads, swap it for this egg
        pe = {egg: {int(k, 16): int(v, 16) for k, v in m.items()} for egg, m in (p.get('per_egg') or {}).items() if m}
        if pe:
            if EB is None and not b.shared.get('eggs'): raise ValueError('roster: per_egg needs eggs, two_eggs or p2_two_eggs before roster')
            bad = [e for e in pe if e not in ('A', 'B')]
            if bad: raise ValueError(f'roster: per_egg names eggs A and B, not {bad[0]}')
            for m in pe.values():
                for k, v in m.items():
                    if not (0 <= k <= 15 and 0 <= v <= 15): raise ValueError('roster: per_egg maps characters 0-15 (hex 0-F)')
                    if v > 11 and v not in data: raise ValueError(f'roster: per_egg gives character {v:X}, which this roster does not define')
                    if k in (0, 1) or v in (0, 1): raise ValueError('roster: per_egg cannot swap the egg or the baby')
            from .eggs import EGG_VAR
            var = EGG_VAR if EB is None else (_legacy.get('combo_p2') if b.family == 'P2' else CP1).VAR
            from .. import rules as RU
            site = RU.find_site(b.input('base'), 'evolved', b.c.word_class)
            w0, w1 = b.out[site], b.out[site + 1]
            if w0 & 0xFE0 != 0xE40 or w1 & 0xF00 != 0x400: raise ValueError(f'roster: the evolution site 0x{site:04X} is not PSET; CALL')
            prog = [('PUSHF',), ('PUSHA',), ('PUSHXP',), ('PUSHXH',), ('PUSHXL',), ('LDI', 'A', 0), ('LDXP', 'A'), ('LDX', 0x5D)]
            for egg, m in sorted(pe.items()):
                prog += [('LDM', 'A', var), ('CPI', 'A', 0 if egg == 'A' else 2), ('JPNZ', f'n{egg}')]
                for k, v in sorted(m.items()):
                    prog += [('CPI', 'MX', k), ('JPNZ', f'n{egg}{k:X}'), ('LDI', 'MX', v), ('JP', 'done'), ('label', f'n{egg}{k:X}')]
                prog += [('label', f'n{egg}')]
            prog += [('label', 'done'), ('POPXL',), ('POPXH',), ('POPXP',), ('POPA',), ('POPF',), ('WORD', w0), ('WORD', w1 & 0xFF)]   # PSET p; JP x: x returns to the site
            ea = small_bank0(prog, 'per egg: swap the new character after the evolution choice')
            b.write(site, [0xE40 | ea >> 8, 0x400 | ea & 0xFF], 'evolution: then the per-egg swap', expect=[w0, w1], kind='code')

        b.note(f'roster: characters {", ".join(f"{c:X}" for c in chars)}; {len(variants)} egg B variants; {len(placed)} new tiles in page{"s" if two else ""} '
               f'{", ".join(f"{q:02X} (index {ix})" for ix, q in sorted(pages.items()))}')

from ..compiler import Sealed as _Hook
