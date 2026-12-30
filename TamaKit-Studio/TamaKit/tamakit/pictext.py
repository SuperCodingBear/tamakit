"""Typed words for pets whose words are pictures drawn by their code (runs of LBPX words, one 8-dot column each,
bit 0 at the top), rewritten in place in the kit's own font (tamakit/pettext.py). Used by the Mothra and the Digital
Monster maps, and for the Umino's age unit.

A word is one or more parts: a run of picture words the code draws from screen column x on. Columns between parts that
the code draws itself (two blank columns from a shared helper, say) stay blank: the layout moves a letter past them.
Nothing here comes from a ROM: the columns are the kit's font, and the original ones are read from the user's dump."""
from . import pettext as PT


class PicTextError(Exception):
    pass


def span(word):
    """{screen column: word address} the word can draw ('cols': [(screen column, address)] for a word whose columns do
    not land on the screen in ROM order; 'parts': runs that do)"""
    if 'cols' in word: return {x: a for x, a in word['cols']}
    out = {}
    for x, addrs in word['parts']:
        for i, a in enumerate(addrs): out[x + i] = a
    return out


def current(W, word):
    """the word's columns as the dump draws them, from its first column to its last"""
    sp = span(word); lo, hi = min(sp), max(sp)
    return [W[sp[x]] & 0xFF if x in sp else 0 for x in range(lo, hi + 1)]


def layout(word, text):
    """{screen column: 8-dot column} for the typed text, centred on the word's span; a letter that would land on a column
    the word cannot draw moves past it"""
    text = text.upper().strip()
    try: PT.letters_ok(text)
    except PT.TextError as e: raise PicTextError(f'{word["name"]}: {e}')
    sp = span(word); lo, hi = min(sp), max(sp)
    letters = []
    for ch in text:
        if ch == ' ': letters.append(None); continue
        letters.append([sum(1 << (PT.TOP + r) for r in range(5) if PT.FONT[ch][r][c] == '#') for c in range(len(PT.FONT[ch][0]))])
    if word.get('rot'):          # a screen the pet shows turned round (the Digital Monster): last letter first, each upside down
        rev8 = lambda v: int(f'{v:08b}'[::-1], 2)
        letters = [None if L is None else [rev8(v) for v in reversed(L)] for L in reversed(letters)]
    def place(start):
        out, x = {}, start
        for L in letters:
            if L is None: x += PT.SPACE; continue
            while any((x + c) not in sp for c in range(len(L))):
                x += 1
                if x > hi: return None
            for c, v in enumerate(L): out[x + c] = v
            x += len(L) + 1
        return out
    if 'cols' in word:               # runs of neighbouring screen columns
        xs = sorted(sp); parts = []
        for x in xs:
            if parts and x == parts[-1][1] + 1: parts[-1] = (parts[-1][0], x)
            else: parts.append((x, x))
    else: parts = [(x, x + len(a) - 1) for x, a in word['parts']]
    def part_of(c): return next(i for i, (a, b) in enumerate(parts) if a <= c <= b)
    best = None
    for start in range(lo, hi + 1):                   # one part if it fits (no hole inside the word), then closest to centred
        p = place(start)
        if p is None: break
        used = (min(p), max(p)) if p else (start, start)
        split = len({part_of(c) for c in p}) if p else 1
        i = part_of(used[0]); a, b = parts[i] if split == 1 else (lo, hi)
        off = (split, abs((used[0] - a) - (b - used[1])))
        if best is None or off < best[0]: best = (off, p)
    if best is None: raise PicTextError(f'{word["name"]}: "{text}" does not fit its {len(sp)} columns')
    return best[1]


def translate(W, words, texts):
    """texts {word name: text} -> {word address: column}"""
    by = {w['name']: w for w in words}; out = {}
    for n, t in texts.items():
        if n not in by: raise PicTextError(f'no word "{n}"')
        if not t: continue
        cols = layout(by[n], t)
        for x, a in span(by[n]).items(): out[a] = cols.get(x, 0)
    return out


def write(W, words, cols):
    known = {a for w in words for a in span(w).values()}
    W2 = list(W); log = []
    for a, v in cols.items():
        a, v = int(a), int(v)
        if a not in known: raise PicTextError(f'word {a:04X} is not part of a word picture')
        if W2[a] >> 8 not in (9, 1): raise PicTextError(f'word {a:04X} is not a picture column')
        if not 0 <= v <= 0xFF: raise PicTextError('a column is 8 dots')
        w = (W2[a] & 0xF00) | v
        if W2[a] != w: log.append(f'word {a:04X} byte {2 * a:04X}: {W2[a]:03X} -> {w:03X}  text'); W2[a] = w
    return W2, log


def check(W, words, frames, names=None):
    """{word name: seen}: each word's columns (as the dump now draws them) found at its place on a screen"""
    bands = set()
    for f in frames:
        for y0 in (0, 8): bands.add(tuple(sum(1 << r for r in range(8) if f[(y0 + r) * 32 + x] == '#') for x in range(32)))
    out = {}
    for w in words:
        if names is not None and w['name'] not in names: continue
        sp = span(w); lo, hi = min(sp), max(sp)
        want = [(x, W[sp[x]] & 0xFF) for x in range(lo, hi + 1) if x in sp]
        out[w['name']] = any(all(b[x] == v for x, v in want) for b in bands)
    return out


def pieces(W, word, frames):
    """[(first, last)] index ranges of the word's columns that the screens show in one piece (a pet that scrolls or
    draws a word in steps never shows it whole); found on the original dump's screens"""
    sp = span(word); cols = [W[sp[x]] & 0xFF for x in sorted(sp)]
    bands = _bands(frames); out = []; i = 0
    while i < len(cols):
        best = 0
        for j in range(len(cols), i, -1):
            seg = tuple(cols[i:j])
            if any(_has(b, seg) for b in bands): best = j; break
        if best == 0: i += 1; continue
        if best - i >= 3 or any(cols[i:best]): out.append((i, best - 1))
        i = best
    return out


def check_pieces(W, word, frames, ps):
    """True when every piece (from the original) appears, with the dump's columns now, on one of these screens"""
    sp = span(word); cols = [W[sp[x]] & 0xFF for x in sorted(sp)]; bands = _bands(frames)
    return bool(ps) and all(any(_has(b, tuple(cols[a:b2 + 1])) for b in bands) for a, b2 in ps)


def _bands(frames):
    out = set()
    for f in frames:
        for y0 in (0, 8): out.add(tuple(sum(1 << r for r in range(8) if f[(y0 + r) * 32 + x] == '#') for x in range(32)))
    return out


def _has(b, seg):
    n = len(seg)
    return any(b[x:x + n] == seg for x in range(33 - n))
