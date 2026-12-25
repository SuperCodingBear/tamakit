# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Scenes: screens you design in layers, shown by the ROM (docs/SCENES.md).

A scene is a 32 x 16 screen made of layers, bottom first. Each layer is a picture of '#' (dark) and '.' dots placed
anywhere (x 0-31, y 0-15, it may hang off the edges), optionally animated: a list of pictures it cycles through, and
a move per frame (dx, dy, wrapping round the screen or not). "opaque": its '.' dots blank what is under it (a window
in front of the sea); otherwise '.' lets the layers below show.

The ROM cannot place a picture on any row (it draws in two 8-row bands), so the build merges each frame of the scene
into one whole-screen picture and shows those in turn, with the minigame engine (tamakit/minigame.py): identical 4 x 8
pieces are stored once, so a quiet scene costs much less than its frames x 64 words.

Tile sizes for the budget (what the user sets aside per project): small 8 x 8, medium 16 x 16, large 32 x 16.
"""

W, H = 32, 16
SIZES = {'small': (8, 8), 'medium': (16, 16), 'large': (32, 16)}


class SceneError(Exception):
    pass


def _cells(rows):
    if not isinstance(rows, list) or not rows or not all(isinstance(r, str) for r in rows): raise SceneError('a picture is a list of rows of # and .')
    if len(rows) > 64 or any(len(r) > 64 for r in rows): raise SceneError('a picture is at most 64 x 64 dots')
    if any(set(r) - set('#.') for r in rows): raise SceneError('pictures use # (dark) and . (light) only')
    return rows


def size_of(rows):
    """the tile size a picture counts as: small, medium or large (or None if bigger than the screen)"""
    w, h = max(len(r) for r in rows), len(rows)
    for k, (sw, sh) in SIZES.items():
        if w <= sw and h <= sh: return k
    return None


def frame(scene, f):
    """frame f of the scene as 16 rows of 32 '#'/'.'"""
    px = [[False] * W for _ in range(H)]
    for i, L in enumerate(scene.get('layers') or []):
        if L.get('hidden'): continue
        pics = L.get('frames') or [L.get('rows')]
        rows = _cells(pics[f % len(pics)])
        dx, dy = (L.get('move') or [0, 0])
        x0, y0 = L.get('x', 0) + dx * f, L.get('y', 0) + dy * f
        wrap = L.get('wrap', False)
        for y, r in enumerate(rows):
            for x, ch in enumerate(r):
                X, Y = x0 + x, y0 + y
                if wrap: X, Y = X % W, Y % H
                if not (0 <= X < W and 0 <= Y < H): continue
                if ch == '#': px[Y][X] = True
                elif L.get('opaque'): px[Y][X] = False
    return [''.join('#' if v else '.' for v in r) for r in px]


def frames(scene):
    n = int(scene.get('frames', 1))
    if not 1 <= n <= 16: raise SceneError(f'{scene.get("name")}: 1-16 frames')
    return [frame(scene, f) for f in range(n)]


def pieces(frs):
    """distinct 4 x 8 pieces over the frames (blank ones are not stored: nothing is drawn for them)"""
    seen = set()
    for fr in frs:
        for band in (0, 8):
            for x in range(0, W, 4):
                p = tuple(r[x:x + 4] for r in fr[band:band + 8])
                if any('#' in q for q in p): seen.add(p)
    return seen


def cost(scene, family='P1', base='P1J'):
    """what the build stores, by the minigame engine's own compile: distinct 4 x 8 pieces (4 words each, in a bank-1 page),
    the drawing routines (bank 1; a piece drawn again right after costs one word) and the scene's code (bank 0)"""
    from . import minigame as MG
    frs = frames(scene)
    code, pcs, _, b1 = MG.compile_game(program(scene), family, base, with_bank1=True)
    words = lambda L: sum(1 for ln in L if ln[0] != 'label')
    return dict(frames=len(frs), pieces=len(pcs), drawing=words(b1), code=words(code), words=4 * len(pcs) + words(b1) + words(code) + 10)


def check(scene):
    nm = scene.get('name')
    if not isinstance(nm, str) or not nm.isidentifier() or len(nm) > 12: raise SceneError('a scene needs a "name": letters, digits, _ (at most 12)')
    if not scene.get('layers'): raise SceneError(f'{nm}: a scene needs at least one layer')
    for L in scene['layers']:
        for pic in (L.get('frames') or [L.get('rows')]): _cells(pic)
        for k in ('x', 'y'):
            if not isinstance(L.get(k, 0), int) or not -64 <= L.get(k, 0) <= 64: raise SceneError(f'{nm}: layer {L.get("name", "?")}: {k} is a whole number')
    hold = scene.get('hold', 8)
    if not isinstance(hold, int) or not 1 <= hold <= 255: raise SceneError(f'{nm}: "hold" (ticks a frame shows) is 1-255')
    frames(scene)
    return True


def program(scene):
    """the scene as a program of the minigame language: shows its frames in turn until A, B or C is pressed (a key
    shown for at least the first frame); with "once", it plays once and leaves"""
    check(scene)
    frs = frames(scene); nm = scene['name']
    pics = {f'f{i}': {'rows': fr} for i, fr in enumerate(frs)}
    hold = scene.get('hold', 8); n = len(frs)
    # one loop whatever the number of frames: the frame is picked by a variable (picture_n), so a frame costs only
    # its pieces and its drawing, not code of its own
    pick = ['picture_n', [f'f{i}' for i in range(n)], 'fr', 0, 'top'] if n > 1 else ['picture', 'f0', 0, 'top']
    body = [['clear'], pick, ['present'], ['wait', hold], ['read_keys'],
            ['if', ['or', ['key', 'A'], ['key', 'B'], ['key', 'C']], [['quit']]],
            ['add', 'fr', 1], ['if', ['==', 'fr', n], [['quit']] if scene.get('once') else [['set', 'fr', 0]]]]
    start = [['start_checks'], ['read_keys'], ['set', 'fr', 0], ['loop', body]]
    return {'name': nm, 'title': scene.get('title', nm.upper())[:8], 'about': f'scene {nm}', 'blank_pieces': 'skip', 'prefer': 'fewest_words', 'vars': ['fr'], 'pictures': pics, 'start': start}
