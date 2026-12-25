# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Data tables of a P1/P2 ROM: decode to editable JSON, encode back to words.

Every table is stored as LBPX / RETD words (each holds one byte; a run of LBPX ending in RETD is read in one go).
Each codec has
  decode(W)            -> editable data (plain JSON: numbers, short hex strings, lists)
  encode(data, W)      -> {address: word} for every word the table owns in this ROM (its footprint)
`W` is the ROM the table lives in; the codec takes the table's place and size from it. encode(decode(W), W)
reproduces W exactly on every base (tests/test_tables.py). An edit that needs more room than the table has is
refused with TableFull.

Tables: settings, evolution, char_state, behaviour, poses_top, poses_bottom, movement, animation, overlays,
sounds, glyphs, texts. Formats: docs/TABLES.md.
"""

class TableFull(Exception):
    pass


class TableError(Exception):
    pass


def H(v, n=4): return f'0x{v:0{n}X}'
def is_lbpx(w): return w & 0xF00 == 0x900
def is_retd(w): return w & 0xF00 == 0x100
def retd(b): return 0x100 | b & 0xFF
def lbpx(b): return 0x900 | b & 0xFF
def run_words(bs): return [lbpx(b) for b in bs[:-1]] + [retd(bs[-1])]
def read_run(W, a, maxw=64):
    """bytes of the LBPX...RETD run at a, and its last address; None if a does not start a run"""
    bs = []
    for k in range(maxw):
        w = W[a + k]
        if is_lbpx(w): bs.append(w & 0xFF)
        elif is_retd(w): bs.append(w & 0xFF); return bs, a + k
        else: return None, None
    return None, None
def nib(b, k): return b >> 4 * k & 0xF


def parse_area(W, lo, hi):
    """split lo..hi into items: ('run', addr, bytes) or ('raw', addr, word)"""
    items, a = [], lo
    while a <= hi:
        bs, e = read_run(W, a, hi - a + 1)
        if bs is not None and e <= hi: items.append(('run', a, bs)); a = e + 1
        else: items.append(('raw', a, W[a])); a += 1
    return items


class Codec:
    name = ''; title = ''
    def decode(self, W): raise NotImplementedError
    def encode(self, data, W): raise NotImplementedError


def check_shared(name, recs, key):
    """a record that shares another's data ('same_as') must not carry values of its own: they would be ignored"""
    for r in recs:
        if 'same_as' in r and set(r) - {key, 'same_as'}:
            raise TableError(f'{name}: {key} {r[key]} shares the data of {key} {r["same_as"]} ("same_as"), so its own values '
                             f'({", ".join(sorted(set(r) - {key, "same_as"}))}) would be ignored. Edit {key} {r["same_as"]} '
                             f'(changes both), or remove "same_as" to give it its own copy (needs room in the table).')


# ------------------------------------------------------------------ settings
FIELDS = [('wake_hour', 0, 2, 'bin'), ('bed_hour', 2, 2, 'bin'), ('hunger_interval_min', 4, 2, 'bin'), ('happy_interval_min', 6, 2, 'bin'),
          ('sickness_countdown_min', 8, 3, 'bin'), ('medicine_nibble', 11, 1, 'bin'), ('weight_min', 12, 2, 'bcd'), ('weight_max', 14, 2, 'bcd'),
          ('evolution_or_lifespan_min', 16, 3, 'bin'), ('discipline_call_ticks', 19, 1, 'bin'), ('discipline_start', 20, 1, 'bin'),
          ('game_odds_P1', 21, 1, 'bin'), ('game_suspense_win_P1', 22, 1, 'bin'), ('game_suspense_lose_P1', 23, 1, 'bin'),
          ('three_bites', 24, 1, 'bin'), ('unused', 25, 1, 'bin')]


class Settings(Codec):
    name = 'settings'; title = 'Per-character settings (sleep, decay, sickness, weight, timers, discipline)'
    INDEX = 0x1558

    def _blocks(self, W):
        idx = [0x1500 | W[self.INDEX + c] & 0xFF for c in range(12)]
        return idx

    def decode(self, W):
        idx = self._blocks(W); chars = []; first = {}
        for c, t in enumerate(idx):
            if t in first: chars.append({'character': c, 'same_as': first[t]}); continue
            first[t] = c
            bs, e = read_run(W, t)
            if bs is None or len(bs) != 13: raise TableError(f'settings block of character {c} at {H(t)} is not 13 words')
            n = [nib(b, k) for b in bs for k in (0, 1)]
            rec = {'character': c}
            for nm, off, cnt, kind in FIELDS:
                v = 0
                for k in reversed(range(cnt)): v = v << 4 | n[off + k]
                rec[nm] = int(f'{v:X}') if kind == 'bcd' and all(x < 10 for x in n[off:off + cnt]) else v
            chars.append(rec)
        return {'characters': chars}

    def encode(self, data, W):
        idx = self._blocks(W); slots = sorted(set(idx)); out = {}
        chars = sorted(data['characters'], key=lambda r: r['character'])
        if [r['character'] for r in chars] != list(range(12)): raise TableError('settings need characters 0-11 exactly once')
        check_shared('settings', chars, 'character')
        uniq = [r for r in chars if 'same_as' not in r]
        if len(uniq) > len(slots): raise TableFull(f'settings: {len(uniq)} separate blocks, room for {len(slots)} (give a character "same_as" another to share)')
        where = {}
        for r, t in zip(uniq, slots):
            n = [0] * 26
            for nm, off, cnt, kind in FIELDS:
                v = r[nm]
                if kind == 'bcd': v = int(str(v), 16)
                if not 0 <= v < 16 ** cnt: raise TableError(f'settings: character {r["character"]} {nm} = {r[nm]} does not fit')
                for k in range(cnt): n[off + k] = v >> 4 * k & 0xF
            for i, w in enumerate(run_words([n[2 * j] | n[2 * j + 1] << 4 for j in range(13)])): out[t + i] = w
            where[r['character']] = t
        for r in chars:
            t = where[r['same_as']] if 'same_as' in r else where[r['character']]
            out[self.INDEX + r['character']] = W[self.INDEX + r['character']] & 0xF00 | t & 0xFF
        return out


# ------------------------------------------------------------------ evolution
class Evolution(Codec):
    name = 'evolution'; title = 'Evolution: for each branch, who the pet becomes by care / discipline mistakes'

    def _where(self, W):
        js = next(a for a in range(0x0DB0, 0x0DD0) if W[a] == 0xFE8); jl = js + 1
        return jl, [0x0D00 | W[jl + i] & 0xFF for i in range(7)]

    def decode(self, W):
        jl, ts = self._where(W); out = []; first = {}
        for i, t in enumerate(ts):
            if t in first: out.append({'branch': i, 'same_as': first[t]}); continue
            first[t] = i
            bs, e = read_run(W, t)
            ents = [{'min_care_mistakes': nib(bs[j], 0), 'min_discipline_mistakes': nib(bs[j], 1), 'next_branch': nib(bs[j + 1], 0),
                     'character': nib(bs[j + 1], 1)} for j in range(0, len(bs), 2)]
            out.append({'branch': i, 'entries': ents})
        return {'branches': out}

    def _region(self, W):
        jl, ts = self._where(W)
        ends = [read_run(W, t)[1] for t in ts]
        return min(ts), max(ends), jl, ts

    MAX_RULES = 6          # per branch: the rules are copied to RAM 0x90-0xA7 for the scan; the RAM after it is used (spare_ram)
    MAX_BRANCHES = 15      # branch numbers 0-14 (M50 is one nibble; F = final)

    def layout(self, data, W, names=None):
        """the room report the app shows before a build: words in the ROM's own table, words this table needs, and
        for each branch its rules, words and problems in plain words. moved = it fits only with the table moved"""
        lo, hi, jl, ts = self._region(W); room = hi - lo + 1
        nm = (lambda c: names.get(c, f'character {c}')) if names else (lambda c: f'character {c}')
        br = sorted(data['branches'], key=lambda b: b['branch']); nb = len(br)
        rep = []; need = 0
        for b in br:
            probs = []
            if 'same_as' in b: rep.append(dict(branch=b['branch'], same_as=b['same_as'], words=0, rules=0, problems=[])); continue
            es = b.get('entries', [])
            if not es: probs.append('has no rules: give it at least one')
            if len(es) > self.MAX_RULES: probs.append(f'has {len(es)} rules; a branch can hold {self.MAX_RULES} (the game copies a branch\'s rules into a small RAM space before reading them). Remove {len(es) - self.MAX_RULES}.')
            if es and (es[-1]['min_care_mistakes'], es[-1]['min_discipline_mistakes']) != (0, 0):
                probs.append('its last rule needs "0 care mistakes and 0 discipline mistakes" so that every pet matches one (the game has no "none matched" case)')
            for k, e in enumerate(es):
                if e['next_branch'] != 15 and not 0 <= e['next_branch'] < nb: probs.append(f'rule {k + 1} goes on to branch {e["next_branch"]}, which does not exist')
                if es[:k] and any(p['min_care_mistakes'] <= e['min_care_mistakes'] and p['min_discipline_mistakes'] <= e['min_discipline_mistakes'] for p in es[:k]):
                    probs.append(f'rule {k + 1} ({nm(e["character"])}) can never be reached: a rule above it always matches first. Move it up.')
            w = 2 * len(es); need += w
            rep.append(dict(branch=b['branch'], words=w, rules=len(es), problems=probs))
        overhead = 1 + 2 * nb                                     # the moved reader: LDX, then a compare and a jump per branch
        return dict(room=room, need=need, branches=rep, stock_branches=len(ts), max_rules=self.MAX_RULES,
                    fits=need <= room and nb == len(ts), moved_words=need + overhead,
                    problems=[f'branch {r["branch"]} {p}' for r in rep for p in r['problems']]
                             + ([f'{nb} branches: the most is {self.MAX_BRANCHES} (0-14)'] if nb > self.MAX_BRANCHES else []))

    def encode(self, data, W):
        lo, hi, jl, ts = self._region(W); out = {}; a = lo; where = {}
        br = sorted(data['branches'], key=lambda b: b['branch']); check_shared('evolution', br, 'branch')
        if [b['branch'] for b in br] != list(range(len(br))): raise TableError('evolution: branches are numbered 0, 1, 2 ... with none missing')
        if len(br) != len(ts): raise TableFull(f'evolution: {len(br)} branches; the game\'s own table has {len(ts)}. The build moves the table to make room for more.')
        bad = [e['next_branch'] for b in br for e in b.get('entries', []) if e['next_branch'] != 15 and e['next_branch'] >= len(br)]
        if bad: raise TableError(f'evolution: a rule goes on to branch {bad[0]}, which does not exist (branches 0-{len(br) - 1}, or final)')
        order = sorted((b for b in br if 'same_as' not in b), key=lambda b: ts[b['branch']])   # keep the stock order
        for b in order:
            bs = []
            for e in b['entries']:
                bs += [e['min_care_mistakes'] | e['min_discipline_mistakes'] << 4, e['next_branch'] | e['character'] << 4]
            if not bs: raise TableError(f'evolution branch {b["branch"]} has no entries')
            ws = run_words(bs)
            if a + len(ws) - 1 > hi:
                L = self.layout(data, W)
                raise TableFull(f'evolution: the rules need {L["need"]} words and the game\'s own table has {L["room"]} '
                                f'({L["room"] // 2} rules, all used by the original game). The build moves the table to a page with more room when it can.')
            for i, w in enumerate(ws): out[a + i] = w
            where[b['branch']] = a; a += len(ws)
        for x in range(a, hi + 1): out[x] = 0xFFF
        for b in br:
            t = where[b['same_as'] if 'same_as' in b else b['branch']]
            out[jl + b['branch']] = W[jl + b['branch']] & 0xF00 | t & 0xFF
        return out


# ------------------------------------------------------------------ character x state grids
class Grid(Codec):
    BASE = 0
    def cells(self, W):
        return [(c, s) for c in range(12) for s in range(0xB) if is_retd(W[self.BASE + c * 16 + s])]
    def decode(self, W):
        g = {}
        for c, s in self.cells(W): g.setdefault(f'{c:X}', {})[f'{s:X}'] = f'{W[self.BASE + c * 16 + s] & 0xFF:02X}'
        return {'grid': g}
    def encode(self, data, W):
        out = {}
        for c, s in self.cells(W):
            v = data['grid'].get(f'{c:X}', {}).get(f'{s:X}')
            if v is None: raise TableError(f'{self.name}: character {c:X} state {s:X} is missing')
            out[self.BASE + c * 16 + s] = retd(int(v, 16))
        return out


class CharState(Grid):
    name = 'char_state'; BASE = 0x0A00
    title = 'Character x state -> poses (byte: low nibble = pose slot A, high nibble = pose slot B, indices into poses_top / poses_bottom)'


class Behaviour(Grid):
    name = 'behaviour'; BASE = 0x0B00
    title = 'Character x state -> behaviour (byte: high nibble = movement script, low nibble = animation pattern)'


# ------------------------------------------------------------------ pose lists
class Poses(Codec):
    PAGE = 0
    def _where(self, W):
        p = self.PAGE << 8
        jp = next(a for a in range(p + 0x60, p + 0x90) if W[a] == 0xFE8)
        return p, [p | W[p + c] & 0xFF for c in range(12)], jp
    def decode(self, W):
        p, idx, jp = self._where(W); starts = sorted(set(idx)) + [jp]; out = []; first = {}
        for c, s in enumerate(idx):
            if s in first: out.append({'character': c, 'same_as': first[s]}); continue
            first[s] = c; e = starts[starts.index(s) + 1]
            out.append({'character': c, 'codes': [f'{W[a] & 0xFF:02X}' for a in range(s, e)]})
        return {'characters': out}
    def encode(self, data, W):
        p, idx, jp = self._where(W); lo = min(idx); out = {}; where = {}; a = lo
        chars = sorted(data['characters'], key=lambda r: r['character']); check_shared(self.name, chars, 'character')
        for r in sorted((r for r in chars if 'same_as' not in r), key=lambda r: idx[r['character']]):
            where[r['character']] = a
            for x in r['codes']:
                if a >= jp: raise TableFull(f'{self.name}: the pose lists need more than the {jp - lo} words before 0x{jp:04X}')
                out[a] = retd(int(x, 16)); a += 1
        if a != jp: raise TableError(f'{self.name}: the pose lists must fill 0x{lo:04X}-0x{jp - 1:04X} exactly ({jp - a} words left; the last character\'s list runs to the end)')
        for r in chars: out[p + r['character']] = retd(where[r['same_as'] if 'same_as' in r else r['character']])
        return out


class PosesTop(Poses):
    name = 'poses_top'; PAGE = 0x0C
    title = 'Pose list per character, top tiles (code: tile = (code & 7F) + 3 at 0x1000 + 16 x tile; bit 7 = mirrored; 7F = blank)'


class PosesBottom(Poses):
    name = 'poses_bottom'; PAGE = 0x0D
    title = 'Pose list per character, bottom tiles (same codes as poses_top)'


# ------------------------------------------------------------------ step tables (movement, animation, overlays, sounds)
class Steps(Codec):
    """an index of entry points into an area of steps; a step is one LBPX...RETD run; a 'jump' step's last byte is
    the offset (in the same page) of the step to continue with"""
    PAGE = 0; INDEX = (0, 0); AREA = (0, 0)
    def index_cells(self, W): return [a for a in range(*self.INDEX) if is_retd(W[a])]
    def area(self, W): return self.AREA
    def step_view(self, bs): return {'bytes': [f'{b:02X}' for b in bs]}
    def step_bytes(self, st): return [int(x, 16) for x in st['bytes']]
    def is_jump(self, bs): return False
    def decode(self, W):
        lo, hi = self.area(W); items = parse_area(W, lo, hi); P = self.PAGE << 8
        at = {a: i for i, (k, a, v) in enumerate(items)}
        def ref(off):
            a = P | off
            return at[a] if a in at and items[at[a]][0] == 'run' else H(a)
        steps = []
        for k, a, v in items:
            if k == 'raw': steps.append({'raw': f'{v:03X}'}); continue
            st = self.step_view(v[:-1] if self.is_jump(v) else v)
            if self.is_jump(v): st['then'] = ref(v[-1])
            steps.append(st)
        idx = {}
        for a in self.index_cells(W): idx[f'{a - self.INDEX[0]:X}'] = ref(W[a] & 0xFF)
        return {'entries': idx, 'steps': steps}
    def encode(self, data, W):
        lo, hi = self.area(W); P = self.PAGE << 8; out = {}; addr = []; a = lo; sizes = []
        for st in data['steps']:
            n = 1 if 'raw' in st else len(self.step_bytes(st)) + ('then' in st)
            addr.append(a); sizes.append(n); a += n
        if a - 1 > hi: raise TableFull(f'{self.name}: the steps need {a - lo} words, the table has {hi - lo + 1} (0x{lo:04X}-0x{hi:04X})')
        def off(r):
            if isinstance(r, int):
                if not 0 <= r < len(addr): raise TableError(f'{self.name}: step {r} does not exist')
                return addr[r] & 0xFF
            return int(r, 16) & 0xFF
        for st, x in zip(data['steps'], addr):
            if 'raw' in st: out[x] = int(st['raw'], 16); continue
            bs = self.step_bytes(st) + ([off(st['then'])] if 'then' in st else [])
            for i, w in enumerate(run_words(bs)): out[x + i] = w
        for x in range(a, hi + 1): out[x] = 0xFFF
        cells = self.index_cells(W)
        for a2 in cells:
            k = f'{a2 - self.INDEX[0]:X}'
            if k not in data['entries']: raise TableError(f'{self.name}: entry {k} is missing')
            out[a2] = retd(off(data['entries'][k]))
        return out


class Movement(Steps):
    name = 'movement'; PAGE = 0x09; INDEX = (0x098B, 0x099B); AREA = (0x099B, 0x09FF)
    title = 'Movement scripts (entry = behaviour high nibble): hold frames, draw flags, x position'
    def is_jump(self, bs): return len(bs) == 3
    def step_view(self, bs): return {'hold': nib(bs[0], 0), 'flags': nib(bs[0], 1), 'x': f'{bs[1]:02X}'}
    def step_bytes(self, st): return [st['hold'] | st['flags'] << 4, int(st['x'], 16)]


class Animation(Steps):
    name = 'animation'; PAGE = 0x0B; INDEX = (0x0BC0, 0x0BCA); AREA = (0x0BCA, 0x0BE7)
    title = 'Animation patterns (entry = behaviour low nibble): hold frames, flags (bit 1 pose slot B, bit 3 mirror)'
    def is_jump(self, bs): return len(bs) == 2
    def step_view(self, bs): return {'hold': nib(bs[0], 0), 'flags': nib(bs[0], 1)}
    def step_bytes(self, st): return [st['hold'] | st['flags'] << 4]


class Overlays(Steps):
    name = 'overlays'; PAGE = 0x0E; AREA = (0x0E0E, 0x0E59)
    title = 'Overlay animations (sun, puffs, Zz, food bites...): small graphic, extra hold, screen position'
    def index_cells(self, W):
        k = 0
        while is_retd(W[0x0E00 + k]) and k < 0x0E: k += 1
        return [0x0E00 + i for i in range(k)]
    INDEX = (0x0E00, 0x0E0E)
    def is_jump(self, bs): return len(bs) == 3
    def step_view(self, bs): return {'glyph': f'{bs[0]:02X}', 'pos': f'{bs[1]:02X}'}
    def step_bytes(self, st): return [int(st['glyph'], 16), int(st['pos'], 16)]


class Sounds(Steps):
    """the sequences start where the code points (LD Y before PlaySound / the Beep routine); those LD Y words are
    part of the footprint, so a sequence may move when the notes before it change length"""
    name = 'sounds'; PAGE = 0x0E; AREA = (0x0E7D, 0x0EFC)
    title = 'Sounds: notes (duration in 27 ms ticks - 1, tone: low nibble pitch 0-7 / 8+ rest, high nibble envelope) and jumps'
    def is_jump(self, bs): return len(bs) == 3
    def step_view(self, bs): return {'dur': bs[0], 'tone': f'{bs[1]:02X}'}
    def step_bytes(self, st): return [st['dur'], int(st['tone'], 16)]
    def refs(self, W):
        """LD Y #start words that feed PlaySound / PlaySoundCount, and the Beep routine's own LD Y"""
        out = []
        for a in range(1, 0x1000):
            w = W[a]
            if w & 0xF00 != 0x500 or (w & 0xFF) not in (0xB7, 0xBC): continue
            for b in range(a - 1, max(a - 6, 0), -1):
                if W[b] & 0xF00 == 0x800: out.append(b); break
        bb = next((a for a in range(0x00B7, 0x00C0) if W[a] & 0xF00 == 0x800), None)
        if bb is not None: out.append(bb)
        lo, hi = self.AREA
        return sorted({a for a in out if lo <= 0x0E00 | W[a] & 0xFF <= hi})
    def index_cells(self, W): return self.refs(W)
    def decode(self, W):
        d = super().decode(W)
        d['entries'] = {H(a): v for a, v in zip(self.refs(W), d['entries'].values())}
        return d
    def encode(self, data, W):
        refs = self.refs(W)
        tmp = dict(data, entries={f'{a - self.INDEX[0]:X}': data['entries'][H(a)] for a in refs})
        out = super().encode(tmp, W)
        for a in refs: out[a] = 0x800 | out[a] & 0xFF                # LD Y #offset (super wrote it as RETD)
        return out
    INDEX = (0, 0)


# ------------------------------------------------------------------ small graphics (8 x 8 glyphs)
class Glyphs(Codec):
    name = 'glyphs'; title = 'Small graphics 0x00-0x3F (8 x 8, used by text, icons, overlays); id 0x40 and up draws blank'
    def valid(self, W, n):
        a = 0x1600 + 8 * n
        return all(is_lbpx(W[a + k]) for k in range(7)) and is_retd(W[a + 7])
    def decode(self, W):
        g = {}
        for n in range(0x40):
            if not self.valid(W, n): continue
            cols = [W[0x1600 + 8 * n + k] & 0xFF for k in range(8)]
            g[f'{n:02X}'] = [''.join('#' if cols[x] >> y & 1 else '.' for x in range(8)) for y in range(8)]
        return {'glyphs': g}
    def encode(self, data, W):
        out = {}
        for n in range(0x40):
            if not self.valid(W, n): continue
            rows = data['glyphs'].get(f'{n:02X}')
            if rows is None or len(rows) != 8 or any(len(r) != 8 for r in rows): raise TableError(f'glyph {n:02X} must be 8 rows of 8 characters')
            cols = [sum(1 << y for y in range(8) if rows[y][x] == '#') for x in range(8)]
            for i, w in enumerate(run_words(cols)): out[0x1600 + 8 * n + i] = w
        return out


# ------------------------------------------------------------------ texts
class Texts(Codec):
    """strings of glyph ids for the text screens: inline (LD X #90 / #98 then LBPX words) and the three text
    subroutines at 0x0BE8 / 0x0BF0 / 0x0BF8 (meal/snack, on/off, happy). A string keeps its length; a shorter
    edit is padded with the blank glyph FF."""
    name = 'texts'; title = 'Text strings (glyph ids; FF = blank)'
    SUBS = (0x0BE8, 0x0BF0, 0x0BF8)
    def strings(self, W):
        out = []
        for a in range(0x1000):
            if W[a] in (0xB90, 0xB98):
                b = a + 1
                while is_lbpx(W[b]) and b - a <= 8: b += 1
                if b > a + 1: out.append((a + 1, b - a - 1, False))
        for a in self.SUBS:
            bs, e = read_run(W, a, 8)
            if bs: out.append((a, e - a + 1, True))
        return out
    def decode(self, W):
        return {'strings': {H(a): [f'{W[a + i] & 0xFF:02X}' for i in range(n)] for a, n, sub in self.strings(W)}}
    def encode(self, data, W):
        out = {}
        for a, n, sub in self.strings(W):
            g = data['strings'].get(H(a))
            if g is None: raise TableError(f'text at {H(a)} is missing')
            if len(g) > n: raise TableFull(f'text at {H(a)} holds {n} glyphs; {len(g)} given')
            bs = [int(x, 16) for x in g] + [0xFF] * (n - len(g))
            ws = run_words(bs) if sub else [lbpx(b) for b in bs]
            for i, w in enumerate(ws): out[a + i] = w
        return out


CODECS = {c.name: c for c in (Settings(), Evolution(), CharState(), Behaviour(), PosesTop(), PosesBottom(), Movement(), Animation(),
                              Overlays(), Sounds(), Glyphs(), Texts())}


def decode_all(W): return {k: c.decode(W) for k, c in CODECS.items()}


def reserved_glyphs(W):
    """small graphics the game draws when nothing should show: the overlay steps that park a graphic off screen
    (position 50) name it (7F = graphic 3F with the extra-hold bit). Editing one would draw it where nothing should be,
    so the editors hide it and the tables module refuses a change to it."""
    ov = CODECS['overlays'].decode(W)['steps']
    return sorted({f'{int(st["glyph"], 16) & 0x3F:02X}' for st in ov if st.get('pos') == '50' and st.get('glyph') not in (None, 'FF')})
