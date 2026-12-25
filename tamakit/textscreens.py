# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""The text screens of a P1 / P2 ROM, found in the emulator, and the 8 x 8 tiles their words are made of.

The words on these screens (MEAL / SNACK, ON / OFF, the status pages' Hungry, Happy, Discipline, Age and weight, the
game screens) are small graphics: 8 x 8 tiles from the table at 0x1600 (tables.Glyphs, ids 00-3F), placed on the
screen's 8-dot grid. A tile can be used by several screens (the heart on every status page, letters two words share).

tour() plays the ROM through every menu icon in the emulator, with B pressed through each screen, and keeps each
screen with at least two tiles on the grid whose dots match a tile of the ROM exactly. That is what was seen, not a
map of the code: a screen the tour does not reach is not listed, and its tiles can still be edited in Tables.
Changing a tile changes it everywhere it is used; the build is the tables module's (params "glyphs").

Some screens are drawn from a text string (tables.Texts: one tile id per cell, FF = the blank tile): Food, Lights,
the game screen, one status page. Their cells can be pointed at another tile: a fresh one (a blank tile the ROM does
not draw anywhere, checked in the emulator: free_tiles), the blank tile FF, or any tile. Those are the screen's
"slots"; the other screens' tiles are placed by the game's code and can only be redrawn."""
import hashlib, json, os, tempfile

ICONS = ['Clock', 'Food', 'Lights', 'Game', 'Medicine', 'Toilet', 'Status', 'Discipline']
MIN_DOTS = 4                         # a tile with fewer dots is too plain to recognise on screen


def _rows(frame): return [frame[y * 32:(y + 1) * 32] for y in range(16)]


def tour(path, W):
    """[dict(id, name, icon, rows (16 x 32), cells [dict(x, y, g)])] for the text screens the tour reaches"""
    from . import emu, tables as T
    glyphs = T.CODECS['glyphs'].decode(W)['glyphs']
    inv = {}
    for k, v in sorted(glyphs.items()):
        if sum(r.count('#') for r in v) >= MIN_DOTS and any(r != '#' * 8 for r in v): inv.setdefault(tuple(v), k)
    seen, out = set(), []
    for icon in range(len(ICONS)):
        pr = emu.menu(345, icon) + [f'{352 + 2 * i}:M' for i in range(6)]
        R = emu.run(path, 366, pr, frames=True)['ram']
        n = 0
        for t in range(348, 366):
            rows = _rows(R[t])
            cells = tuple((x, y, inv[c]) for y in (0, 8) for x in (0, 8, 16, 24)
                          if (c := tuple(rows[y + k][x:x + 8] for k in range(8))) in inv)
            if len(cells) < 2 or cells in seen: continue
            seen.add(cells); n += 1
            out.append(dict(id=f'{icon}.{n}', name=ICONS[icon] + (f' {n}' if n > 1 else ''), icon=icon, t=t, rows=rows,
                            cells=[dict(x=x, y=y, g=g) for x, y, g in cells]))
    sets = [frozenset((c['x'], c['y'], c['g']) for c in s['cells']) for s in out]          # a screen inside another: drop it
    out = [s for i, s in enumerate(out) if not any(i != j and sets[i] < sets[j] for j in range(len(out)))]
    for icon in range(len(ICONS)):        # number what is left, in order
        for n, s in enumerate([s for s in out if s['icon'] == icon], 1): s['id'], s['name'] = f'{icon}.{n}', ICONS[icon] + (f' {n}' if n > 1 else '')
    for s in out:                         # one screen of an icon keeps the plain name
        if sum(1 for o in out if o['icon'] == s['icon']) == 1: s['name'] = ICONS[s['icon']]
    return out


def slots(screen, strings):
    """the text string a screen is drawn from, and its cells: (address, [dict(i, x, y, g, covered)]) or (None, []).
    Row 0 is the string's first 4 ids, row 1 the next 4. A cell the string leaves blank but the screen shows a tile in
    (the menu arrow, drawn over it) is "covered": the string does not decide what shows there."""
    buf = {((c['y'] // 8) * 4 + c['x'] // 8): c['g'] for c in screen['cells']}
    best = None
    for a, v in strings.items():
        if len(v) not in (4, 8) or all(x == 'FF' for x in v): continue
        if any(i not in buf and v[i] != 'FF' for i in range(len(v))): continue          # the string draws a tile the screen does not show
        if any(i in buf and v[i] != 'FF' and v[i] != buf[i] for i in range(len(v))): continue
        n = sum(1 for i in range(len(v)) if v[i] != 'FF')
        if n and (best is None or n > best[0]): best = (n, a, v)
    if not best: return None, []
    _, a, v = best
    return a, [dict(i=i, x=(i % 4) * 8, y=(i // 4) * 8, g=v[i], covered=v[i] == 'FF' and i in buf) for i in range(len(v))]


PATTERN = ['#.#.#.#.', '.#.#.#.#'] * 4


def free_tiles(W, cache=None):
    """blank tiles nothing draws: blank in the ROM, not used by a text string, an overlay step or the overlay parking
    (tables.reserved_glyphs), and, drawn with a pattern, never seen on any screen of the tour and of 20 minutes of play
    with presses. Returns [tile id] (cached by the ROM's hash)."""
    from . import emu, tables as T
    data = bytes(b for w in W for b in (w >> 8, w & 0xFF)); sha = hashlib.sha256(data).hexdigest()
    cf = os.path.join(cache, f'free_tiles_{sha[:16]}.json') if cache else None
    if cf and os.path.exists(cf): return json.load(open(cf))
    G = T.CODECS['glyphs'].decode(W)['glyphs']; strings = T.CODECS['texts'].decode(W)['strings']
    used = {x for v in strings.values() for x in v} | {f'{int(st["glyph"], 16) & 0x3F:02X}' for st in T.CODECS['overlays'].decode(W)['steps'] if st.get('glyph') not in (None, 'FF')}
    cand = [k for k, v in sorted(G.items()) if all(r == '.' * 8 for r in v) and k not in used and k not in T.reserved_glyphs(W)]
    scripts = [emu.menu(345, icon) + [f'{352 + 2 * i}:M' for i in range(6)] for icon in range(len(ICONS))]
    scripts.append([f'{t}:{"LMR"[t % 3]}' for t in range(360, 1500, 7)])
    def frames(words, k):
        with tempfile.NamedTemporaryFile(suffix='.bin', delete=False) as f: f.write(bytes(b for w in words for b in (w >> 8, w & 0xFF))); p = f.name
        try: return [emu.run(p, 366 if i < len(ICONS) else 1500, sc, frames=True)['ram'] for i, sc in enumerate(scripts)]
        finally: os.remove(p)
    stock = frames(W, None); free = []
    for k in cand:
        G2 = dict(G); G2[k] = PATTERN; W2 = list(W)
        for a, w in T.CODECS['glyphs'].encode({'glyphs': G2}, W).items(): W2[a] = w
        if frames(W2, k) == stock: free.append(k)
    if cf: os.makedirs(cache, exist_ok=True); json.dump(free, open(cf, 'w'))
    return free


def check_slots(path, W, scr):
    """the cells of each string screen whose tile the string really decides, checked in the emulator: every blank cell
    of the string is pointed at a visible tile and the screen is played again; a cell that still does not show it
    is drawn over by the game (the menu arrow's column) and is marked covered"""
    from . import emu, tables as T
    G = T.CODECS['glyphs'].decode(W)['glyphs']; strings = T.CODECS['texts'].decode(W)['strings']
    probe = max((k for k in G if k not in T.reserved_glyphs(W)), key=lambda k: sum(r.count('#') for r in G[k]))
    for s in scr:
        s['string'], s['slots'] = slots(s, strings)
        test = [x for x in s['slots'] if x['g'] == 'FF' and not x['covered']]
        if not test: continue
        X = {'strings': dict(strings)}; v = list(strings[s['string']])
        for x in test: v[x['i']] = probe
        X['strings'][s['string']] = v; W2 = list(W)
        for a, w in T.CODECS['texts'].encode(X, W).items(): W2[a] = w
        with tempfile.NamedTemporaryFile(suffix='.bin', delete=False) as f: f.write(bytes(b for w in W2 for b in (w >> 8, w & 0xFF))); p = f.name
        try: rows = _rows(emu.run(p, s['t'] + 1, emu.menu(345, s['icon']) + [f'{352 + 2 * i}:M' for i in range(6)], frames=True)['ram'][s['t']])
        finally: os.remove(p)
        for x in test:
            if [rows[x['y'] + k][x['x']:x['x'] + 8] for k in range(8)] != G[probe]: x['covered'] = True
    return scr


def screens(W, cache=None):
    """tour() of a ROM given as words, with each string screen's cells checked (check_slots); cached by the ROM's hash"""
    data = bytes(b for w in W for b in (w >> 8, w & 0xFF)); sha = hashlib.sha256(data).hexdigest()
    cf = os.path.join(cache, f'text_{sha[:16]}.json') if cache else None
    if cf and os.path.exists(cf): return json.load(open(cf))
    with tempfile.NamedTemporaryFile(suffix='.bin', delete=False) as f: f.write(data); p = f.name
    try: s = check_slots(p, W, tour(p, W))
    finally: os.remove(p)
    if cf: os.makedirs(cache, exist_ok=True); json.dump(s, open(cf, 'w'))
    return s
