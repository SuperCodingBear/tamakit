# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Shared mods (.tkmod): one JSON file with a title, author, description, the ROM it needs, a preview drawn only
from the mod's own pictures, and the project. It never carries ROM content:

- a character's poses are written as the dots that differ from the ROM's own pose: null when none do (the app writes
  every pose of an edited character), else {"toggle": [[x, y], ...]}; the opener's own ROM fills them back. A pose of
  a new character (12, 13: no pose of the ROM's own) is written whole;
- the preview is drawn when the mod is opened, from the opener's ROM, so the file carries none;
- what is left is checked as tools/audit_rom_content.py checks the repository: no 8 x 8 block of drawing equal to the
  ROM's own art, and no run of 6 words of the ROM, anywhere in the file. A mod that still holds some is refused, with
  where it is.
"""
import copy, datetime, json
from . import sprites as S

FORMAT = 'tamakit-mod/1'


class ModError(Exception):
    pass


def _pictures(obj, path=()):
    """every picture in the project: a list of 8 or more rows of '#' and '.' of one length"""
    if isinstance(obj, list):
        if len(obj) >= 8 and all(isinstance(r, str) and r and set(r) <= {'#', '.'} for r in obj) and len({len(r) for r in obj}) == 1:
            yield path, obj; return
        for i, x in enumerate(obj): yield from _pictures(x, path + (i,))
    elif isinstance(obj, dict):
        for k, x in obj.items(): yield from _pictures(x, path + (k,))


def _numbers(obj, path=()):
    if isinstance(obj, list):
        if len(obj) >= 6 and all(isinstance(x, int) and 0 <= x <= 0xFFF for x in obj): yield path, obj
        for i, x in enumerate(obj): yield from _numbers(x, path + (i,))
    elif isinstance(obj, dict):
        for k, x in obj.items(): yield from _numbers(x, path + (k,))


def rom_art(W):
    """the ROM's own 8 x 8 drawings (8 graphic words in a row, LBPX), as column bytes, as the audit finds them"""
    out = set()
    for i in range(len(W) - 8):
        c = tuple(w & 0xFF for w in W[i:i + 8])
        if all(0x900 <= w <= 0x9FF for w in W[i:i + 8]) and len(set(c)) > 2: out.add(c)
    return out


def _cols(rows, x, y):
    return tuple(sum(1 << k for k in range(8) if rows[y + k][x + j] == '#') for j in range(8))


def rom_tiles(W):
    """the ROM's character halves (16 x 8 sprite tiles), as 16 column bytes, each also mirrored; blank and near-blank left out"""
    from . import sprites as S
    out = set()
    for t in range(S.TILE_LO, S.TILE_HI + 1):
        if not S.is_tile(W, t): continue
        c = tuple(S.tile_cols(W, t))
        if sum(bin(x).count('1') for x in c) >= 6: out.add(c); out.add(c[::-1])
    return out


def art_hits(project, W, limit=8):
    """[(where, x, y)]: blocks of the project's pictures equal to the ROM's own art: 8 x 8 drawings (any column) and
    16 x 8 character halves (any column, mirrored too), in bands of 8 rows"""
    art, tiles, out = rom_art(W), rom_tiles(W), []
    for path, rows in _pictures(project):
        for y in range(0, len(rows) - 7, 8):
            if len(rows[0]) >= 16 and any(tuple(_cols(rows, x, y) + _cols(rows, x + 8, y)) in tiles for x in range(len(rows[0]) - 15)):
                out.append(('/'.join(map(str, path)), 0, y)); continue
            for x in range(len(rows[0]) - 7):
                if _cols(rows, x, y) in art:
                    out.append(('/'.join(map(str, path)), x, y)); break
            if len(out) >= limit: return out
    return out


def word_hits(project, W, n=6):
    wins = {tuple(W[i:i + n]) for i in range(len(W) - n + 1) if len(set(W[i:i + n])) >= 3}
    return ['/'.join(map(str, p)) for p, xs in _numbers(project) if any(tuple(xs[i:i + n]) in wins for i in range(len(xs) - n + 1))]


def _stock_frames(W):
    ps = S.poses(W)
    return {c: [S.frame(W, t, b) for t, b in ps[c]] for c in ps}


def strip_stock(project, W):
    """poses as the dots that differ from the ROM's own (null: none); -> (project, poses left as they are)"""
    p = copy.deepcopy(project); stock = _stock_frames(W); n = 0
    for m in p['modules']:
        if m['use'] != 'sprites': continue
        for k, spec in (m.get('params') or {}).get('characters', {}).items():
            c = int(k, 16)
            if 'frames' not in spec or c not in stock: continue
            for i, fr in enumerate(spec['frames']):
                if i >= len(stock[c]) or not isinstance(fr, list): continue
                d = [[x, y] for y, (a, b) in enumerate(zip(fr, stock[c][i])) for x, (u, v) in enumerate(zip(a, b)) if u != v]
                spec['frames'][i] = {'toggle': d} if d else None
                n += not d
    return p, n


def fill_stock(project, W):
    """the poses back from the opener's own ROM"""
    p = copy.deepcopy(project); stock = _stock_frames(W)
    for m in p['modules']:
        if m['use'] != 'sprites': continue
        for k, spec in (m.get('params') or {}).get('characters', {}).items():
            c = int(k, 16)
            if 'frames' not in spec: continue
            out = []
            for i, fr in enumerate(spec['frames']):
                if fr is None or isinstance(fr, dict):
                    if c not in stock or i >= len(stock[c]): raise ModError(f'the mod changes pose {i + 1} of character {c}, which this ROM does not have: it was made for another ROM')
                    rows = [list(r) for r in stock[c][i]]
                    for x, y in (fr or {}).get('toggle', []): rows[y][x] = '.' if rows[y][x] == '#' else '#'
                    out.append([''.join(r) for r in rows])
                else: out.append(fr)
            spec['frames'] = out
    return p


def preview(project, k=4, changed=None):
    """up to k pictures, drawn for the opener (a full project): changed poses first, then scenes, then games' pictures"""
    out = []
    for m in project['modules']:
        if m['use'] == 'sprites':
            for key, spec in (m.get('params') or {}).get('characters', {}).items():
                out += [fr for i, fr in enumerate(spec.get('frames') or []) if fr and (changed is None or (key, i) in changed)]
    for path, rows in _pictures({k: v for k, v in enumerate(project['modules']) if v['use'] != 'sprites'}):
        if any('#' in r for r in rows): out.append(rows)
    return out[:k]


def make(project, W, title, author='', description='', kit=''):
    p, kept = strip_stock(project, W)
    p.pop('placement', None)
    hits = art_hits(p, W)
    if hits:
        where = '; '.join(f'{w} (column {x}, row {y})' for w, x, y in hits[:4])
        raise ModError(f'this mod still holds pictures equal to the ROM\'s own art, which a mod must not carry: {where}. '
                       'Change those pictures, or leave them out, then share it.')
    nums = word_hits(p, W)
    if nums: raise ModError(f'this mod holds runs of the ROM\'s own words ({", ".join(nums[:4])}), which a mod must not carry')
    if not (title or '').strip(): raise ModError('a mod needs a title')
    inp = p.get('inputs') or {}
    return {'format': FORMAT, 'title': title.strip()[:60], 'author': (author or '').strip()[:60], 'description': (description or '').strip()[:1000],
            'made': datetime.date.today().isoformat(), 'kit': kit, 'made_with': __import__('tamakit').MADE_WITH, 'needs': {k: v for k, v in inp.items() if k in ('base', 'egg_b')},
            'size': 'original size (12 KB)' if p.get('target', 'real12') == 'real12' else '16 KB',
            'poses_as_the_rom': kept, 'project': p}


def open_mod(mod, W):
    """-> (the full project for this ROM, a preview of the mod's own changes drawn with this ROM)"""
    if not isinstance(mod, dict) or mod.get('format') != FORMAT: raise ModError('that is not a TamaKit mod (.tkmod)')
    if not isinstance(mod.get('project'), dict) or not isinstance(mod['project'].get('modules'), list): raise ModError('the mod file is damaged: no project in it')
    changed = {(k, i) for m in mod['project']['modules'] if m['use'] == 'sprites' for k, spec in (m.get('params') or {}).get('characters', {}).items()
               for i, fr in enumerate(spec.get('frames') or []) if fr is not None}
    p = fill_stock(mod['project'], W)
    return p, preview(p, changed=changed)
