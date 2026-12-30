"""The TamaOtch's menu words, typed (docs/TAMAOTCH_MAP.md, "Menu words").

Its words are routines that call shared glyph routines (one column a word), so one word cannot be retyped without
changing others. But the whole set is known: fourteen words, all of whose code lies in 0x1680-0x16FF and 0x1781-0x17D7,
and every way into it (three fixed entries, eleven calls that can be pointed elsewhere). So the set is retyped
together: those 215 words are laid out again with the kit's own letters, each word drawing no wider than the
original did (the game clears the screen before each of them: seen in the emulator). A letter used twice or more on a page is a routine of its own (three columns and a gap); one used once
is drawn where it stands; runs of blank columns use the game's helper (0x1056-0x105A: 5 to 1 blanks)."""
import itertools
from . import pettext as PT
from .cpu6200 import Cpu


class ToTextError(Exception):
    pass


HEARTS = (0x4F0, 0x4F8, 0x4F0, 0x0F8)                 # the retiring screen's row of hearts (0x17F0 / 0x17F8), last one a jump
# name, original entry, columns of each line, the calls to it (address of the CALL / JP word; its PSET is the word before) or None = fixed entry
WORDS = [('Food: meal', 0x1696, (24,), (0x11E5,)), ('Food: snack', 0x16B3, (24,), (0x11E8, 0x11ED)), ('Food: letter', 0x17B0, (24,), (0x11F0,)),
         ('Status: discipline', 0x16C4, (24,), (0x1183,)), ('Status: hunger', 0x16D0, (24,), (0x116D,)), ('Status: happy', 0x16D3, (32,), (0x1173,)),
         ('Status: practice', 0x16F3, (31,), (0x1189,)), ('Lights: on', 0x16E0, (16,), (0x11DD,)), ('Lights: off', 0x16E2, (16,), (0x11E0,)),
         ('Training: ad-lib', 0x1781, (32,), None), ('Training: dancing', 0x1788, (24,), None), ('Training: acting', 0x1795, (24,), None),
         ('Retiring', 0x179D, (32,), (0x1465,)), ('A visitor (two lines)', 0x17C3, (40, 48), (0x1DB1, 0x1DB7))]
WIDTHS = {w[0]: w[2] for w in WORDS}
ENGLISH = {'Food: meal': 'MEAL', 'Food: snack': 'SNACK', 'Food: letter': 'LETTER', 'Status: discipline': 'RULE', 'Status: hunger': 'FOOD', 'Status: happy': 'HAPPY',
           'Status: practice': 'TRAIN', 'Lights: on': 'ON', 'Lights: off': 'OFF', 'Training: ad-lib': 'ADLIB', 'Training: dancing': 'DANCE', 'Training: acting': 'ACT',
           'Retiring': 'RETIRE', 'A visitor (two lines)': 'WHO IS IT?/HELLO'}
REGION = {0x16: (0x1680, 0x1700), 0x17: (0x1781, 0x17D8)}
SHAPE = ([5782, 5828, 5875, 6017, 6045, 6083], 'e79fb59fb3d84ce2cc2c42366ea4d21336eb360c4b667e0c521dc68f8ed9914b')


def names(): return [w[0] for w in WORDS]


def original(W): return matches(W,SHAPE)


def _glyph(ch):
    G = PT.FONT[ch]; return tuple(sum(1 << (PT.TOP + r) for r in range(5) if G[r][c] == '#') for c in range(len(G[0])))


def _items(name, text, width, exact=False):
    """[('L', letter) | ('B', blanks)] for one line, at most width columns wide (exact: blanks up to it)"""
    try: PT.letters_ok(text)
    except PT.TextError as e: raise ToTextError(f'{name}: {e}')
    out = [('B', 1)]; n = 1
    for ch in text:
        if ch == ' ': out.append(('B', PT.SPACE)); n += PT.SPACE
        else: out.append(('L', ch)); n += len(_glyph(ch)) + 1
    if n - 1 > width: raise ToTextError(f'{name}: "{text}" is {n - 1} columns wide; there is room for {width}')
    if n > width: out.append(('X', -1))               # the last letter's gap is past the end
    elif n < width and exact: out.append(('B', width - n))
    m = []
    for k, v in out:                                  # neighbouring blanks together
        if k == 'B' and m and m[-1][0] == 'B': m[-1] = ('B', m[-1][1] + v)
        else: m.append((k, v))
    return m


def lines_of(name, text):
    w = next(x for x in WORDS if x[0] == name); parts = [p.strip().upper() for p in str(text).split('/')]
    if len(w[2]) == 1 and len(parts) > 1: raise ToTextError(f'{name}: one line')
    if len(parts) > len(w[2]): raise ToTextError(f'{name}: {len(w[2])} lines, written LINE ONE/LINE TWO')
    return parts + [''] * (len(w[2]) - len(parts))


def _code(name, text, shared):
    """[(word, letter or None)]: a CALL / JP to a shared letter has its low byte filled in later"""
    w = next(x for x in WORDS if x[0] == name); out = []
    if name == 'Retiring': out.append((0xB00, None))
    ls = lines_of(name, text)
    for k, (t, width) in enumerate(zip(ls, w[2])):
        if k: out += [(0xF5E, None), (0xA03, None)]    # RST C ; ADCXH 3: from column 40 of the top band to the lower band
        for kind, v in _items(name, t, width, exact=k + 1 < len(ls)):
            if kind == 'B':
                while v: b = min(v, 5); out.append((0x900 if b == 1 else 0x500 | 0x5B - b, None)); v -= b
            elif kind == 'L':
                if v in shared: out.append((0x400, v))
                else: out += [(0x900 | c, None) for c in _glyph(v)] + [(0x900, None)]
            else:
                if out[-1][1]: out[-1:] = [(0x900 | c, None) for c in _glyph(out[-1][1])]      # drawn in full without its gap
                else: out.pop()
    if name == 'Retiring': return out + [(0xB80, None)] + [(h, None) for h in HEARTS]
    last, letter = out[-1]
    if letter: out[-1] = (0x000, letter)               # a call at the end becomes a jump
    elif last >> 8 == 9: out[-1] = (0x100 | last & 0xFF, None)
    else: out.append((0xFDF, None))
    return out


def layout(texts):
    """texts for every word -> ({address: word}, {name: entry}); raises ToTextError when they do not fit"""
    free = [w[0] for w in WORDS if w[3] is not None and w[0] != 'Retiring']; fixed = [w for w in WORDS if w[3] is None]; best = None
    for mask in itertools.product((0x16, 0x17), repeat=len(free)):
        page = dict(zip(free, mask)); page.update({w[0]: 0x17 for w in fixed}); page['Retiring'] = 0x17; plan = {}; over = 0
        for p, (lo, hi) in REGION.items():
            ws = [n for n in page if page[n] == p]; cnt = {}
            for n in ws:
                for t in lines_of(n, texts[n]):
                    for ch in t.replace(' ', ''): cnt[ch] = cnt.get(ch, 0) + 1
            shared = {ch for ch, c in cnt.items() if c >= 2}
            code = {n: _code(n, texts[n], shared) for n in ws}; used = {ch for c in code.values() for _, ch in c if ch}
            total = sum(map(len, code.values())) + sum(len(_glyph(ch)) + 1 for ch in used); plan[p] = (code, used, total); over += max(0, total - (hi - lo))
        if best is not None and over > best[0]: continue
        if over == 0:
            r = _place(plan)
            if r: return r
        if best is None or over < best[0]: best = (over, None)
    raise ToTextError(f'these words need about {max(best[0], 1)} more words of ROM than there are: use shorter words, or more of the same letters')


def _place(plan):
    out, entry = {}, {}
    for p, (lo, hi) in REGION.items():
        code, used, _ = plan[p]; gaps = [[lo, hi]]; at = {}
        def take(n, where=None):
            for g in sorted(gaps, key=lambda g: g[1] - g[0]) if where is None else [g for g in gaps if g[0] == where]:
                if g[1] - g[0] >= n: a = g[0]; g[0] += n; return a
            return None
        jumps = {}
        if p == 0x17:
            fx = [w for w in WORDS if w[3] is None]; ends = [w[1] for w in fx[1:]] + [hi]; gaps = [[w[1], e] for w, e in zip(fx, ends)]
            for w in fx:
                n = w[0]; a = take(len(code[n]), w[1])
                if a is None:
                    if take(1, w[1]) is None: return None
                    jumps[w[1]] = n; continue
                at[n] = a; entry[n] = w[1]
        todo = [(len(code[n]), n, None) for n in code if n not in at] + [(len(_glyph(ch)) + 1, None, ch) for ch in used]
        la = {}
        for size, n, ch in sorted(todo, key=lambda t: -t[0]):
            a = take(size)
            if a is None: return None
            if n: at[n] = a; entry.setdefault(n, a)
            else: la[ch] = a
        for a, n in jumps.items(): out[a] = at[n] & 0xFF; entry[n] = a
        for ch, a in la.items():
            for i, c in enumerate(_glyph(ch)): out[a + i] = 0x900 | c
            out[a + len(_glyph(ch))] = 0x100
        for n, c in code.items():
            for i, (w, ch) in enumerate(c): out[at[n] + i] = w | (la[ch] & 0xFF if ch else 0)
    return out, entry


def full(texts):
    """the typed words with the English set in the places left empty"""
    bad = [n for n in texts if n not in ENGLISH]
    if bad: raise ToTextError(f'no word "{bad[0]}"')
    return {n: (texts.get(n) or ENGLISH[n]) for n in ENGLISH}


def write(W, texts):
    """-> (W2, log): the whole set laid out again. The greeting must be retyped too (it borrows two of the old glyphs):
    the caller sees to it."""
    if not original(W): raise ToTextError('the menu words are not where the map expects them (already retyped?): start from the original dump')
    texts = full(texts); code, entry = layout(texts); W2 = list(W); log = []; why = {}
    for p, (lo, hi) in REGION.items():
        for a in range(lo, hi): W2[a] = code.get(a, 0xFFF); why[a] = 'menu words'
    for name, _, _, calls in WORDS:
        for c in calls or ():
            W2[c] = (W[c] & 0xF00) | entry[name] & 0xFF; W2[c - 1] = 0xE40 | entry[name] >> 8 & 0x1F; why[c] = why[c - 1] = f'call to {name}'
    for a in range(len(W)):
        if W2[a] != W[a]: log.append(f'word {a:04X} byte {2 * a:04X}: {W[a]:03X} -> {W2[a]:03X}  {why.get(a, "menu words")}')
    for name in texts:
        want = [c for k, (t, width) in enumerate(zip(lines_of(name, texts[name]), WIDTHS[name])) for c in columns(name, t, width, k + 1 < len(WIDTHS[name]))]
        got = drawn(W2, name)[:len(want)]
        if got != want: raise ToTextError(f'{name}: did not draw as laid out')
    return W2, log


def columns(name, text, width, exact=False):
    out = []
    for k, v in _items(name, text, width, exact): out += [0] * v if k == 'B' else list(_glyph(v)) + [0] if k == 'L' else []
    return out[:width]


def entry_of(W, name):
    """where a word is entered in this ROM: its fixed entry, or what its first call points at"""
    _, e, _, calls = next(w for w in WORDS if w[0] == name)
    return e if calls is None else (W[calls[0] - 1] & 0x1F) << 8 | W[calls[0]] & 0xFF


def drawn(W, name):
    """the columns the word's routine draws, in order, run on the kit's CPU"""
    e = entry_of(W, name); c = Cpu(W); sent = 0x1FFE; c.sp = 0xDD; c.m[0xDF], c.m[0xDE], c.m[0xDD] = 0xF, 0xF, 0xE; c.x = 0x300; c.pc = e; c.np = e >> 8; out = []
    for _ in range(600):
        if c.pc == sent: return out
        w = W[c.pc]
        if w >> 8 in (9, 1): out.append(w & 0xFF)
        c.step()
    raise ToTextError(f'{name}: its routine did not end')


def on_screen(W, frames, names_=None):
    """{word: True | False}: each word's columns seen on a screen with nothing left over to its right (a longer word's
    tail, say) up to the original's width; a word no screen of the tour shows is left out"""
    bands = {tuple(sum(1 << r for r in range(8) if f[(y0 + r) * 32 + x] == '#') for x in range(32)) for f in frames for y0 in (0, 8)}; out = {}
    for name, _, widths, _ in WORDS:
        if names_ is not None and name not in names_: continue
        cols = drawn(W, name)
        if len(widths) > 1 or name == 'Retiring': cols = cols[:min(len(cols), widths[0])]
        while cols and cols[-1] == 0: cols.pop()
        while cols and cols[0] == 0: cols.pop(0)
        hits = [(b, x) for b in bands for x in range(33 - len(cols)) if list(b[x:x + len(cols)]) == cols and (x == 0 or b[x - 1] == 0)]
        if hits: out[name] = any(not any(b[x + len(cols):min(32, x + widths[0])]) for b, x in hits)
    return out

from .sites import matches, fingerprint
