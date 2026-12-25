# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
from . import Module


class Tables(Module):
    title = 'Edit data tables'
    description = ('Writes edited data tables (settings, evolution, poses, movement, animation, overlays, sounds, '
                   'small graphics, texts...) back into the ROM. Get the editable form with '
                   '`python3 -m tamakit tables dump BASE TABLE`, change it, and give it here: params {"TABLE": data}. '
                   'Only words that change are written; each is checked against the base first. Put this module '
                   'before modules that move tables (bank1_tables, two-egg modules).')
    params = {t: None for t in ('settings', 'evolution', 'char_state', 'behaviour', 'poses_top', 'poses_bottom', 'movement',
                                'animation', 'overlays', 'sounds', 'glyphs', 'texts')}
    params.update(charmap=None, glyph_images=None, text_lines=None)
    # text_lines: {"0x0BE8": ["MEAL", "SNACK"]}: draw the words into the glyphs that string owns (each row of the
    # string = its non-blank glyphs); refused if another string or an overlay shares one of those glyphs
    # charmap: {"A": "2A", ...}: letter -> glyph id, so a text string can be written as "MEAL" (space = FF blank)
    # glyph_images: [{"image": "font.png", "ids": ["28", "29"], "row": 0, "scale": 1, "spacing": 1}]: 8 x 8 pictures

    def plan(self, b, p):
        from .. import tables as T
        order = [e['use'] for e in b.c.p['modules']]
        later = [m for m in ('bank1_tables', 'two_eggs', 'p2_two_eggs', 'overlays_bank1') if m in order and order.index(m) < order.index(self.id)]
        if later: raise ValueError(f'put "tables" before {", ".join(later)} in the project (they move the tables)')
        if 'p2_two_eggs' in order and [k for k, v in p.items() if v and k != 'evolution']:      # evolution: bank 0, the same in both eggs
            raise ValueError('with p2_two_eggs only the evolution table can be edited yet (it rebuilds both eggs\' other tables from the input ROMs)')
        import os
        from .. import sprites as S
        p = dict(p)
        if p.get('evolution'):
            named = {e['character'] for br in p['evolution']['branches'] for e in br['entries']}
            ros = next((e.get('params', {}) for e in b.c.p['modules'] if e['use'] == 'roster'), None)
            have = {int(k, 16) for k in (ros or {}).get('characters', {})}
            extra = sorted(c for c in named if c > 11 and c not in have)
            if extra:
                raise ValueError(f'evolution names character{"s" if len(extra) > 1 else ""} {", ".join(str(c) for c in extra)}: '
                                 + ('add them in the roster module' if ros is not None else 'characters 12-13 need the roster module (16 KB)'))
        if p.get('glyph_images'):
            if 'two_eggs' in order: raise ValueError('glyph edits with two_eggs would change only the first egg; not supported yet')
            g = p['glyphs'] or T.CODECS['glyphs'].decode(b.out)
            for spec in p['glyph_images']:
                path = spec['image'] if os.path.isabs(spec['image']) else os.path.join(b.c.project_dir, spec['image'])
                try: pics = S.load_frames(path, len(spec['ids']), size=8, **{k: spec[k] for k in ('row', 'scale', 'spacing', 'margin', 'threshold', 'invert') if k in spec})
                except (S.SpriteError, OSError) as e: raise ValueError(f'glyph_images: {e}') from None
                for gid, pic in zip(spec['ids'], pics):
                    if gid.upper() not in g['glyphs']: raise ValueError(f'glyph_images: {gid} is not a glyph slot of this ROM')
                    g['glyphs'][gid.upper()] = pic
            p['glyphs'] = g
        if p.get('text_lines'):
            if 'two_eggs' in order: raise ValueError('text_lines with two_eggs would change only the first egg; not supported yet')
            from .font import line_pictures
            strings = T.CODECS['texts'].decode(b.out)['strings']
            ov = T.CODECS['overlays'].decode(b.out)['steps']
            ov_ids = {int(st['glyph'], 16) & 0x3F for st in ov if 'glyph' in st and st['glyph'] != 'FF'}
            g = p['glyphs'] or T.CODECS['glyphs'].decode(b.out)
            for addr, lines in p['text_lines'].items():
                ids = strings.get(addr.upper().replace('0X', '0x'))
                if ids is None: raise ValueError(f'text_lines: no text string at {addr} (see `tables dump BASE texts`)')
                for r, line in enumerate(lines):
                    row = [x for x in ids[4 * r:4 * r + 4] if x != 'FF']
                    if not row: raise ValueError(f'text_lines {addr}: row {r + 1} has no glyphs of its own')
                    for x in row:
                        others = [k for k, v in strings.items() if k != addr.upper().replace('0X', '0x') and x in v]
                        if others or int(x, 16) in ov_ids:
                            raise ValueError(f'text_lines {addr}: glyph {x} is also used by ' + (f'text {others[0]}' if others else 'an overlay animation') + '; drawing words into it would change that too')
                    try: pics = line_pictures(line, len(row))
                    except ValueError as e: raise ValueError(f'text_lines {addr} row {r + 1}: {e}') from None
                    for x, pic in zip(row, pics): g['glyphs'][x] = pic
            p['glyphs'] = g
        if p.get('texts') and p.get('charmap') is not None:
            cm = {k: v.upper() for k, v in p['charmap'].items()}; cm.setdefault(' ', 'FF')
            t = dict(p['texts']); t['strings'] = dict(t['strings'])
            for k, v in t['strings'].items():
                if isinstance(v, str):
                    bad = sorted({ch for ch in v if ch not in cm})
                    if bad: raise ValueError(f'texts {k}: no glyph for {"".join(bad)!r} in charmap')
                    t['strings'][k] = [cm[ch] for ch in v]
            p['texts'] = t
        elif p.get('texts') and any(isinstance(v, str) for v in p['texts']['strings'].values()):
            raise ValueError('texts written as letters need a charmap (letter -> glyph id); see `tables glyphsheet`')
        for name, data in p.items():
            if data is None or name in ('charmap', 'glyph_images', 'text_lines'): continue
            if name in ('glyphs',) and 'two_eggs' in order:
                raise ValueError('glyph edits with two_eggs would change only the first egg (the second egg has its own copy); not supported yet')
            if name == 'glyphs':
                stock_g = T.CODECS['glyphs'].decode(b.out)['glyphs']
                touched = [k for k in T.reserved_glyphs(b.out) if data['glyphs'].get(k) != stock_g.get(k)]
                if touched: raise ValueError(f'glyphs: graphic {touched[0]} is the one the game draws off screen when nothing should show; leave it as it is')
            if name == 'evolution':
                L = T.CODECS['evolution'].layout(data, b.out)
                if L['problems']: raise ValueError('evolution: ' + '; '.join(L['problems']))
            try: new = T.CODECS[name].encode(data, b.out)
            except T.TableFull as e:
                if name != 'evolution': raise ValueError(f'{name}: {e}') from None
                self.move_evolution(b, data); continue
            except T.TableError as e: raise ValueError(f'{name}: {e}') from None
            changed = sorted(a for a, w in new.items() if b.out[a] != w)
            run = []
            def flush():
                if run: b.write(run[0], [new[a] for a in range(run[0], run[0] + len(run))], f'{name} table',
                                expect=b.out[run[0]:run[0] + len(run)], kind='data' if name != 'sounds' else None)
            for a in changed:
                if run and run[0] + len(run) == a: run.append(a)
                else: flush(); run = [a]
            flush()
            b.note(f'{name}: {len(changed)} words changed')

    def move_evolution(self, b, data):
        """The edited evolution rules do not fit the game's own table (21 rules, all used), or there are more branches.
        The game's own 54 words in page 0D (the rules, the reader and its jump list) are rewritten at their fixed
        addresses: the reader and a jump list with a place for every branch, then as many branches as fit beside
        them; a branch that does not fit goes to bank 1 (bank 0 is full in the stock ROMs), entered with interrupts off
        by 4 words left in page 0D (PUSHF; DI; PSET; JP) and left through the door (its last RETD becomes LBPX, then
        PSET; JP 0x0A04 = POPF; RET). A branch in page 0D is the game's LBPX ... RETD words; RETD returns to the
        caller. Words of the old area left over are free room."""
        BK = 0x0A04
        from .. import tables as T
        C = T.CODECS['evolution']; W = b.out
        lo, hi, jl, ts = C._region(W)
        lk = jl - 5; end = jl + len(ts) - 1                               # the reader: LDX 90; LDI B,0; ADDI A; ADCI B; JPBA
        if [W[lk], W[lk + 1], W[lk + 4]] != [0xB90, 0xE10, 0xFE8] or lo >> 8 != end >> 8:
            raise ValueError('evolution: the table reader is not the one this kit knows, so the table cannot be given more room')
        call = [0xE40 | lk >> 8, 0x400 | lk & 0xFF]
        sites = [a for a in range(len(W) - 1) if W[a:a + 2] == call]
        if len(sites) != 1: raise ValueError('evolution: the table reader is called from more than one place, so the table cannot be given more room')
        br = sorted(data['branches'], key=lambda x: x['branch']); n = len(br)
        own = {x['branch']: x for x in br if 'same_as' not in x}
        words = {}
        for k, x in own.items():
            bs = []
            for e in x['entries']: bs += [e['min_care_mistakes'] | e['min_discipline_mistakes'] << 4, e['next_branch'] | e['character'] << 4]
            words[k] = T.run_words(bs)
        L = jl - lk                                                   # 5
        room = end - lo + 1 - L - n                                   # after the reader and the jump list
        if room < 0: raise ValueError(f'evolution: {n} branches leave no room in the table\'s page (at most {end - lo + 1 - L - 2})')
        # which branches stay in page 0D: largest set that fits, the rest each cost 2 words there
        near, used = [], 0
        for k in sorted(own, key=lambda k: len(words[k])):
            far_left = len(own) - len(near) - 1
            if used + len(words[k]) + 4 * far_left <= room: near.append(k); used += len(words[k])
        far = [k for k in own if k not in near]
        if used + 4 * len(far) > room: raise ValueError('evolution: not enough room in the table\'s page even for the jumps to the moved branches')
        lst = lo + L; a = lst + n; at = {}; fixed = {}
        for k in sorted(near): at[k] = a; fixed.update({a + i: w for i, w in enumerate(words[k])}); a += len(words[k])
        tramp = {}
        for k in sorted(far): tramp[k] = a; at[k] = a; a += 4
        # the reader at the start of the area: B:A = branch + the jump list's low byte; JPBA
        fixed.update({lo: 0xB90, lo + 1: 0xE10, lo + 2: 0xC00 | lst & 0xF, lo + 3: 0xC50 | lst >> 4 & 0xF, lo + 4: 0xFE8})
        for x in br: fixed[lst + x['branch']] = at[x.get('same_as', x['branch'])] & 0xFF        # JP (page-local)
        for addr in sorted(fixed): b.write(addr, [fixed[addr]], 'evolution: reader, jump list and rules (rewritten)', expect=[W[addr]], kind='code')
        for k in far:
            body = [('WORD', w) for w in words[k][:-1]] + [('WORD', 0x900 | words[k][-1] & 0xFF), ('PSET', BK >> 8), ('JP', BK & 0xFF)]
            b.block(f'Evo{k}', [('label', f'Evo{k}')] + body)        # either bank: the same way in (DI) and out (the door)
            b.write_later(tramp[k], 4, lambda Lb, k=k: [0xFCA, 0xF57, 0xE40 | Lb[f'Evo{k}'] >> 8 & 0x1F, Lb[f'Evo{k}'] & 0xFF], f'evolution: to branch {k}',
                          expect=W[tramp[k]:tramp[k] + 4])
        if a <= end: b.release(a, end, 'evolution: left over of the rewritten table')
        b.write(sites[0] + 1, [0x400 | lo & 0xFF], 'evolution: call the rewritten reader', expect=[call[1]], kind='code')
        b.note(f'evolution: {sum(len(x.get("entries", [])) for x in br)} rules in {n} branches; the table is rewritten in page 0D '
               f'(branches {", ".join(map(str, sorted(near))) or "none"} there, {", ".join(map(str, sorted(far))) or "none"} moved out of page 0D); '
               f'{max(0, end - a + 1)} words of it left free')
