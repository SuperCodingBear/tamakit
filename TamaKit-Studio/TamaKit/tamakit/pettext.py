"""Typed words for the other pets' text screens: lay a word out in the kit's own small font across a label's cells, then
choose which glyph each cell points at (docs/OTHER_PETS.md, "Text").

A pet's labels are runs of cells, each cell a word holding a glyph number (the Angel: LBPX words; FF draws nothing).
Several cells, even in different labels, can point at one glyph (the Angel's オ starts オン, オフ and おなか). plan() keeps
that safe: a glyph is redrawn only if every cell that uses it is being retyped, and a cell that needs a drawing no
glyph can give gets a spare glyph (one the game was never seen drawing). The font is the kit's own (3 x 5 capitals,
digits, a few marks); nothing in it comes from a ROM."""

FONT = {
    'A': ['.#.', '#.#', '###', '#.#', '#.#'], 'B': ['##.', '#.#', '##.', '#.#', '##.'], 'C': ['.##', '#..', '#..', '#..', '.##'],
    'D': ['##.', '#.#', '#.#', '#.#', '##.'], 'E': ['###', '#..', '##.', '#..', '###'], 'F': ['###', '#..', '##.', '#..', '#..'],
    'G': ['.##', '#..', '#.#', '#.#', '.##'], 'H': ['#.#', '#.#', '###', '#.#', '#.#'], 'I': ['###', '.#.', '.#.', '.#.', '###'],
    'J': ['..#', '..#', '..#', '#.#', '.#.'], 'K': ['#.#', '#.#', '##.', '#.#', '#.#'], 'L': ['#..', '#..', '#..', '#..', '###'],
    'M': ['#...#', '##.##', '#.#.#', '#...#', '#...#'], 'N': ['#..#', '##.#', '#.##', '#..#', '#..#'], 'O': ['.#.', '#.#', '#.#', '#.#', '.#.'],
    'P': ['##.', '#.#', '##.', '#..', '#..'], 'Q': ['.#.', '#.#', '#.#', '##.', '.##'], 'R': ['##.', '#.#', '##.', '#.#', '#.#'],
    'S': ['.##', '#..', '.#.', '..#', '##.'], 'T': ['###', '.#.', '.#.', '.#.', '.#.'], 'U': ['#.#', '#.#', '#.#', '#.#', '###'],
    'V': ['#.#', '#.#', '#.#', '#.#', '.#.'], 'W': ['#...#', '#...#', '#.#.#', '##.##', '#...#'], 'X': ['#.#', '#.#', '.#.', '#.#', '#.#'],
    'Y': ['#.#', '#.#', '.#.', '.#.', '.#.'], 'Z': ['###', '..#', '.#.', '#..', '###'],
    '0': ['###', '#.#', '#.#', '#.#', '###'], '1': ['.#', '##', '.#', '.#', '.#'], '2': ['##.', '..#', '.#.', '#..', '###'],
    '3': ['##.', '..#', '.#.', '..#', '##.'], '4': ['#.#', '#.#', '###', '..#', '..#'], '5': ['###', '#..', '##.', '..#', '##.'],
    '6': ['.##', '#..', '###', '#.#', '###'], '7': ['###', '..#', '.#.', '.#.', '.#.'], '8': ['###', '#.#', '###', '#.#', '###'],
    '9': ['###', '#.#', '###', '..#', '##.'], '?': ['##.', '..#', '.#.', '...', '.#.'], '!': ['#', '#', '#', '.', '#'],
    '-': ['..', '..', '##', '..', '..'], '.': ['.', '.', '.', '.', '#'], "'": ['#', '#', '.', '.', '.'], '/': ['..#', '..#', '.#.', '#..', '#..'],
    '+': ['...', '.#.', '###', '.#.', '...'], ':': ['.', '#', '.', '#', '.'],
}
SPACE = 2              # columns for a space
TOP = 2                # the font's top row in an 8-row cell (rows 2-6, as the toys' own kana sit)


class TextError(Exception):
    pass


def letters_ok(s):
    bad = sorted({c for c in s.upper() if c != ' ' and c not in FONT})
    if bad: raise TextError(f'the kit\'s font has no {" ".join(bad)} (capitals, digits and - . \' / + : ? ! only)')


def word_cols(s, top=TOP):
    """columns of 8 dots (bit 0 at the top) for the word in the kit's font, one blank column between letters"""
    letters_ok(s); out = []; prev = ' '
    for ch in s.upper():
        if ch == ' ': out += [0] * SPACE; prev = ch; continue
        g = FONT[ch]
        if prev != ' ': out.append(0)
        prev = ch
        out += [sum(1 << (top + r) for r in range(5) if g[r][c] == '#') for c in range(len(g[0]))]
    while out and out[0] == 0: out.pop(0)
    while out and out[-1] == 0: out.pop()
    return out


def width(s): return len(word_cols(s))


def place(s, cells, widths, span=None, align='centre'):
    """the word's columns split over the label's cells: {cell index: tuple of columns}. Centred on the span the original
    word filled (span = (first, last) cell index) when it fits there, otherwise on the whole label; or from the first
    cell (align='left': two 3-dot letters per cell, so a pet with few glyphs needs as few as possible)"""
    cols = word_cols(s); total = sum(widths)
    if len(cols) > total: raise TextError(f'"{s}" is {len(cols)} dots wide; this label has room for {total}')
    lo, hi = span if span else (0, len(cells) - 1)
    room = sum(widths[lo:hi + 1])
    if len(cols) > room: lo, hi, room = 0, len(cells) - 1, total
    start = 0 if align == 'left' else sum(widths[:lo]) + (room - len(cols)) // 2
    line = [0] * total; line[start:start + len(cols)] = cols
    out = {}; x = 0
    for i, w in enumerate(widths): out[i] = tuple(line[x:x + w]); x += w
    return out


def plan(labels, texts, cur_cols, uses, spares):
    """labels: [dict(name, cells=[(cell address, glyph or 0xFF)], widths=[...])]; texts {name: word}; cur_cols(glyph) ->
    its columns; uses {glyph: set of cell addresses (every cell, also in labels not being retyped)}; spares: glyphs the
    game never draws. -> (cells {address: glyph or 0xFF}, glyphs {glyph: [columns]}, notes)"""
    want = {}                                    # cell address -> columns wanted (None: blank)
    for L in labels:
        s = texts.get(L['name'])
        if s is None: continue
        s = s.strip()
        gl = [g for _, g in L['cells']]
        orig = [i for i, g in enumerate(gl) if g != 0xFF]
        span = (orig[0], orig[-1]) if orig else None
        for i, cols in place(s, [a for a, _ in L['cells']], L['widths'], span, L.get('align', 'centre')).items():
            want[L['cells'][i][0]] = cols if any(cols) else None
    cell_glyph = {a: g for L in labels for a, g in L['cells']}
    free = [g for g in dict.fromkeys(g for a in want for g in [cell_glyph[a]] if g != 0xFF) if uses.get(g, set()) <= set(want)]
    pool = free + [g for g in spares if g not in free and not uses.get(g)]
    width_of = lambda g: len(cur_cols(g))
    drawings = list(dict.fromkeys(c for c in want.values() if c))
    taken = {}; out_cells = {}; out_glyphs = {}; notes = []
    for d in drawings:                           # keep a cell's own glyph where it can be
        for a, c in want.items():
            g = cell_glyph[a]
            if c == d and g in free and g not in taken.values() and width_of(g) == len(d): taken[d] = g; break
    for d in drawings:
        if d in taken: continue
        g = next((g for g in pool if g not in taken.values() and width_of(g) == len(d)), None)
        if g is None: raise TextError(f'not enough glyphs: these words need {len(drawings)} different cells and {len(pool)} glyphs can be redrawn (retype more labels to free theirs, shorten a word, or reuse letter pairs: the same drawing shares a glyph)')
        taken[d] = g
        if g in spares and g not in free: notes.append(f'glyph {g:02X} (never seen drawn by the game) now holds part of a word')
    for a, c in want.items():
        g = taken[c] if c else 0xFF
        if g != cell_glyph[a]: out_cells[a] = g
    for d, g in taken.items():
        if list(cur_cols(g)) != list(d): out_glyphs[g] = list(d)
    return out_cells, out_glyphs, notes
