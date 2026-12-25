# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Character sprites: browse, export, import.

A character frame is 16 x 16 pixels: a top tile (rows 0-7) and a bottom tile (rows 8-15). Each character has a
list of poses in poses_top / poses_bottom (same length); a pose code picks tile (code & 7F) + 3, whose 16 columns
are 16 words at 0x1000 + 16 x tile (bit 0 = top row); bit 7 of the code mirrors the tile left-right; 7F = no tile.
Character tiles live in slots 0x03-0x4F; slots from 0x80 up are never drawn.

Import rules (never guess silently):
  - the image must have exactly 2 colours (dark = on), unless a threshold is given;
  - its size must match the layout exactly (frame 16 x 16, optional scale, margin, spacing);
    a size that does not fit is refused with the sizes that would;
  - the number of frames must equal the character's number of poses (shown by `sprites list`);
  - new tiles come from the tiles only the replaced characters use, plus unused tile slots; a set that needs
    more is refused with the count needed and available. Identical tiles and mirror images share a slot; an
    unchanged tile keeps its stock code.
"""
from . import tables as T

TILE_LO, TILE_HI = 0x03, 0x4F
BLANK = 0x7F


class SpriteError(Exception):
    pass


def tile_cols(W, t):
    a = 0x1000 + 16 * t; return [W[a + k] & 0xFF for k in range(16)]


def is_tile(W, t):
    a = 0x1000 + 16 * t
    return all(T.is_lbpx(W[a + k]) for k in range(15)) and T.is_retd(W[a + 15])


def code_cols(W, code):
    if code == BLANK: return [0] * 16
    cols = tile_cols(W, (code & 0x7F) + 3)
    return cols[::-1] if code & 0x80 else cols


def poses(W):
    """{char: [(top code, bottom code), ...]}"""
    top = T.CODECS['poses_top'].decode(W)['characters']; bot = T.CODECS['poses_bottom'].decode(W)['characters']
    get = lambda lst, c: lst[c]['codes'] if 'codes' in lst[c] else get(lst, lst[c]['same_as'])
    return {c: [(int(a, 16), int(b, 16)) for a, b in zip(get(top, c), get(bot, c))] for c in range(12)}


def frame(W, top, bot):
    """16 rows of 16 '#'/'.'"""
    tc, bc = code_cols(W, top), code_cols(W, bot)
    return [''.join('#' if (tc if y < 8 else bc)[x] >> (y % 8) & 1 else '.' for x in range(16)) for y in range(16)]


def usage(W):
    """{tile: set(characters)} for every tile a pose uses"""
    u = {}
    for c, ps in poses(W).items():
        for codes in ps:
            for code in codes:
                if code != BLANK: u.setdefault((code & 0x7F) + 3, set()).add(c)
    return u


def browse(W):
    """character browser data: poses with their frames, the states that show them, tile use"""
    ps = poses(W); u = usage(W)
    cs = T.CODECS['char_state'].decode(W)['grid']
    out = {}
    for c, lst in ps.items():
        states = {}
        for s, v in cs.get(f'{c:X}', {}).items():
            b = int(v, 16); states.setdefault(b & 0xF, []).append(f'{s} (A)'); states.setdefault(b >> 4, []).append(f'{s} (B)')
        own = sorted(t for t, users in u.items() if users == {c})
        out[c] = dict(poses=[dict(index=i, top=f'{a:02X}', bottom=f'{b:02X}', frame=frame(W, a, b), states=states.get(i, [])) for i, (a, b) in enumerate(lst)],
                      own_tiles=len(own), shared_tiles=sorted(f'{t:02X}' for t, users in u.items() if c in users and len(users) > 1))
    free = [t for t in range(TILE_LO, TILE_HI + 1) if is_tile(W, t) and t not in u]
    return dict(characters=out, unused_tile_slots=[f'{t:02X}' for t in free])


# ------------------------------------------------------------------ images
def export_png(W, chars, path, scale=1):
    """one row per character, one 16 x 16 frame per pose, 1 px gap; the same layout import_png reads back"""
    from PIL import Image
    ps = poses(W); n = max(len(ps[c]) for c in chars)
    im = Image.new('1', (n * 17 - 1, len(chars) * 17 - 1), 1)
    for r, c in enumerate(chars):
        for i, (a, b) in enumerate(ps[c]):
            f = frame(W, a, b)
            for y in range(16):
                for x in range(16):
                    if f[y][x] == '#': im.putpixel((i * 17 + x, r * 17 + y), 0)
    if scale > 1: im = im.resize((im.width * scale, im.height * scale), Image.NEAREST)
    im.save(path)
    return dict(frame=16, spacing=1, scale=scale, rows=[dict(character=c, frames=len(ps[c])) for c in chars])


def load_frames(path, frames, row=0, scale=1, margin=0, spacing=1, threshold=None, invert=False, size=16, flip=()):
    """read `frames` frames of row `row` from an image laid out like export_png; returns [16 rows of '#'/'.']"""
    from PIL import Image
    im = Image.open(path).convert('RGBA')
    bg = Image.new('RGBA', im.size, (255, 255, 255, 255)); bg.alpha_composite(im); g = bg.convert('L')
    colours = sorted(set(g.getdata()))
    if threshold is None and len(colours) > 2:
        raise SpriteError(f'{path}: {len(colours)} shades of grey; the LCD has 2. Give a threshold (0-255) to convert, or save a 1-bit image.')
    cut = threshold if threshold is not None else (colours[0] + colours[-1]) / 2 if len(colours) == 2 else 128
    on = lambda v: (v < cut) != invert
    cell = size * scale; pitch = (size + spacing) * scale
    need_w = 2 * margin * scale + frames * cell + (frames - 1) * spacing * scale
    need_h_min = 2 * margin * scale + (row + 1) * cell + row * spacing * scale
    if g.width < need_w or g.height < need_h_min:
        raise SpriteError(f'{path} is {g.width} x {g.height}; {frames} frames of {size} x {size} at scale {scale} with spacing {spacing} '
                          f'and margin {margin} need at least {need_w} x {need_h_min}. Nothing is cropped or stretched: check the layout.')
    if (g.width - 2 * margin * scale + spacing * scale) % pitch:
        raise SpriteError(f'{path}: width {g.width} is not a whole number of {size}-pixel frames at scale {scale}, spacing {spacing}, '
                          f'margin {margin}; the layout is ambiguous, so nothing is imported.')
    out = []
    for i in range(frames):
        x0, y0 = margin * scale + i * pitch, margin * scale + row * pitch
        rows = []
        for y in range(size):
            r = ''
            for x in range(size):
                block = [g.getpixel((x0 + x * scale + dx, y0 + y * scale + dy)) for dy in range(scale) for dx in range(scale)]
                vals = {on(v) for v in block}
                if len(vals) > 1: raise SpriteError(f'{path}: frame {i}, pixel ({x},{y}) is not a solid {scale} x {scale} block; is the scale right?')
                r += '#' if vals.pop() else '.'
            rows.append(r)
        out.append([r[::-1] for r in rows] if i in flip else rows)
    return out


def export_glyphs_png(W, path, scale=4):
    """all 64 small graphics, 8 per row with 1 px gaps (import layout: size 8, spacing 1), plus their ids"""
    from PIL import Image
    im = Image.new('1', (8 * 9 - 1, 8 * 9 - 1), 1)
    for n in range(0x40):
        cols = [W[0x1600 + 8 * n + k] & 0xFF for k in range(8)]
        for x in range(8):
            for y in range(8):
                if cols[x] >> y & 1: im.putpixel(((n % 8) * 9 + x, (n // 8) * 9 + y), 0)
    if scale > 1: im = im.resize((im.width * scale, im.height * scale), Image.NEAREST)
    im.save(path)
    return dict(size=8, spacing=1, scale=scale, layout='id n at row n // 8, column n % 8')


def preview_png(frames_by_char, path, scale=6):
    """what will be imported: each character's frames as the LCD shows them, enlarged, with a pixel grid"""
    from PIL import Image, ImageDraw
    n = max(len(f) for f in frames_by_char.values()); cell = 16 * scale + 6
    im = Image.new('RGB', (n * cell + 4, len(frames_by_char) * (cell + 12) + 4), (210, 220, 200)); d = ImageDraw.Draw(im)
    for r, (c, fr) in enumerate(sorted(frames_by_char.items())):
        d.text((2, r * (cell + 12)), f'character {c:X}', fill=(0, 0, 0))
        for i, f in enumerate(fr):
            x0, y0 = 4 + i * cell, 12 + r * (cell + 12)
            for y in range(16):
                for x in range(16):
                    col = (30, 40, 30) if f[y][x] == '#' else (190, 200, 180)
                    d.rectangle([x0 + x * scale, y0 + y * scale, x0 + x * scale + scale - 2, y0 + y * scale + scale - 2], fill=col)
    im.save(path)


# ------------------------------------------------------------------ allocation
def plan(W, new, share=False):
    """new: {char: [frame (16 rows)]}. Returns (tile writes {tile: 16 column bytes}, pose codes {char: [(top, bottom)]}, report).
    Unchanged halves keep their stock codes, so an unchanged character imports byte-identical. Only when that runs out
    of slots is it planned again with share=True: an unchanged half then reuses a tile already placed with the same
    picture (two stock tiles can be equal), which frees slots."""
    ps = poses(W); u = usage(W)
    for c, fr in new.items():
        if len(fr) != len(ps[c]):
            raise SpriteError(f'character {c:X} has {len(ps[c])} poses; {len(fr)} frames given (one per pose, in pose order)')
        for i, f in enumerate(fr):
            if len(f) != 16 or any(len(r) != 16 for r in f): raise SpriteError(f'character {c:X} frame {i} is not 16 x 16')
    replaced = set(new)
    pool = sorted(t for t, users in u.items() if users <= replaced) + \
           [t for t in range(TILE_LO, TILE_HI + 1) if is_tile(W, t) and t not in u]
    keep = {t: tile_cols(W, t) for t in range(TILE_LO, TILE_HI + 1) if is_tile(W, t) and t in u and not u[t] <= replaced}   # tiles others still use
    placed = {}                                       # tile -> 16 column bytes (new content)
    def half(f, top): return [sum(1 << y for y in range(8) if f[y + (0 if top else 8)][x] == '#') for x in range(16)]
    def find(cols):
        for src in (placed, keep):
            for t, cc in src.items():
                if cc == cols: return t - 3
                if cc[::-1] == cols: return (t - 3) | 0x80
        return None
    free = list(pool); codes = {c: [[None, None] for _ in new[c]] for c in new}
    halves = [(c, i, k, half(f, k == 0)) for c in sorted(new) for i, f in enumerate(new[c]) for k in (0, 1)]
    # pass 1: blank halves, and halves that did not change keep their stock code and tile
    for c, i, k, cols in halves:
        stock = ps[c][i][k]
        if not any(cols): codes[c][i][k] = BLANK; continue
        if stock != BLANK and code_cols(W, stock) == cols:
            t = (stock & 0x7F) + 3
            if t in keep or placed.get(t) == tile_cols(W, t): codes[c][i][k] = stock
            elif share and (code := find(cols)) is not None: codes[c][i][k] = code   # the same picture already placed: no second slot
            elif t in free: free.remove(t); placed[t] = tile_cols(W, t); codes[c][i][k] = stock
    # pass 2: everything else shares an identical / mirrored tile, or takes a free slot
    for c, i, k, cols in halves:
        if codes[c][i][k] is not None: continue
        code = find(cols)
        if code is None:
            if not free:
                if not share: return plan(W, new, share=True)
                # count what it really needs: every half not blank and not shared with a tile other characters keep
                own = {tuple(min(h, h[::-1])) for _, _, _, h in halves if any(h) and not any(cc in (h, h[::-1]) for cc in keep.values())}
                raise SpriteError(f'not enough tile slots: the redrawn poses of {", ".join(f"{x:X}" for x in sorted(replaced))} need '
                                  f'{len(own)} tiles of their own and {len(pool)} slots are open to them (their own tiles plus any unused slots). '
                                  f'{len(own) - len(pool)} too many. '
                                  'To free some: link a half to one another character already has ("Use a half from a character"), '
                                  'make halves the same as each other or mirror images, leave a half blank, or redraw fewer halves.')
            t = free.pop(0); placed[t] = cols; code = t - 3
        codes[c][i][k] = code
    codes = {c: [tuple(p) for p in v] for c, v in codes.items()}
    rep = dict(pool=len(pool), used=len(placed), left=len(free))
    return placed, codes, rep
