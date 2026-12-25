# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
import os
from . import Module

LAYOUT = ('row', 'scale', 'margin', 'spacing', 'threshold', 'invert', 'flip')


class Sprites(Module):
    title = 'Character sprites from images'
    description = ('Replaces characters\' frames with pictures from images. params: {"characters": {"5": {"image": '
                   '"mimi.png", "row": 0, "scale": 1, "spacing": 1, "margin": 0, "threshold": null, "invert": false, '
                   '"flip": []}}} or {"5": {"frames": [[16 rows of 16 "#"/"."], ...]}} (inline, as the app writes them). One 16 x 16 frame per pose, in pose order (see `python3 -m tamakit sprites list BASE`); '
                   'images use the layout `sprites export` writes. Tiles come from the replaced characters\' own tiles '
                   'and unused slots. Put this module before modules that move tables.')
    params = {'characters': {}}

    def plan(self, b, p):
        from .. import sprites as S, tables as T
        order = [e['use'] for e in b.c.p['modules']]
        for m in ('two_eggs', 'p2_two_eggs'):
            if m in order: raise ValueError(f'sprites with {m} would change only the first egg (the second has its own graphics pages); not supported yet')
        if any(m in order and order.index(m) < order.index(self.id) for m in ('bank1_tables', 'tables')):
            raise ValueError('put "sprites" before bank1_tables and tables in the project')
        ps = S.poses(b.out); new = {}
        for k, spec in p['characters'].items():
            c = int(k, 16)
            unknown = set(spec) - set(LAYOUT) - {'image', 'frames'}
            if unknown: raise ValueError(f'sprites: character {k}: unknown setting(s) {", ".join(sorted(unknown))}')
            if 'frames' in spec:                   # inline: one 16 x 16 picture per pose, rows of '#' (dark) and '.'
                fr = spec['frames']
                if len(fr) != len(ps[c]): raise ValueError(f'sprites: character {k}: {len(fr)} frames given, it has {len(ps[c])} poses')
                for i, f in enumerate(fr):
                    if len(f) != 16 or any(len(r) != 16 or set(r) - set('#.') for r in f):
                        raise ValueError(f'sprites: character {k}: frame {i} must be 16 rows of 16 "#" or "."')
                new[c] = [list(f) for f in fr]; continue
            path = spec['image'] if os.path.isabs(spec['image']) else os.path.join(b.c.project_dir, spec['image'])
            try: new[c] = S.load_frames(path, len(ps[c]), **{x: spec[x] for x in LAYOUT if x in spec})
            except (S.SpriteError, OSError) as e: raise ValueError(f'sprites: character {k}: {e}') from None
        try: placed, codes, rep = S.plan(b.out, new)
        except S.SpriteError as e: raise ValueError(f'sprites: {e}') from None
        for t, cols in sorted(placed.items()):
            a = 0x1000 + 16 * t
            ws = T.run_words(cols)
            if b.out[a:a + 16] != ws: b.write(a, ws, f'sprite tile {t:02X}', expect=b.out[a:a + 16], kind='data')
        for name, k in (('poses_top', 0), ('poses_bottom', 1)):
            d = T.CODECS[name].decode(b.out)
            for r in d['characters']:
                if r['character'] in codes: r['codes'] = [f'{pair[k]:02X}' for pair in codes[r['character']]]
            out = T.CODECS[name].encode(d, b.out)
            for a, w in sorted(out.items()):
                if b.out[a] != w: b.write(a, [w], f'{name} codes', expect=[b.out[a]], kind='data')
        b.note(f'tile slots: {rep["used"]} used of {rep["pool"]} available, {rep["left"]} left')
