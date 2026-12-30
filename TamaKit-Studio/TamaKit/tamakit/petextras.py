"""Text and sound for the pets on the shared mapped-pet page (tamakit/petmaps.py): one interface over the three ways
their words and jingles are stored (docs/OTHER_PETS.md).

  Mothra           words as pictures (tamakit/pictext.py); nibble jingles (tamakit/petsound.py)
  Morino           glyph labels, the Angel's scheme (tamakit/angel.py with the Morino's spec); P1-style jingles
  TamaOtch         the greeting (its own columns); its own call-pair jingles (tamakit/petsound.py call_*)
  Digital Monster  words as pictures, columns placed by screen x (tamakit/digimon.py TEXT); nibble jingles read from each dump
"""
from . import bases


def kind(pm):
    key = getattr(pm, 'KEY', '')
    if key == 'mothra': return 'mothra'
    if key == 'morino': return 'morino'
    if key.startswith('digimon'): return 'digimon'
    if key == 'tamaotch': return 'tamaotch'
    if key == 'umino': return 'umino'
    return None


def _sound_cfg(pm, path):
    from . import mothra, morino, digimon, tamaotch
    k = kind(pm)
    if k == 'mothra': return 'nib', mothra.SOUND
    if k == 'morino': return 'p1', morino.SOUND
    if k == 'digimon': return 'nib', digimon.sound_cfg(path)
    if k == 'tamaotch': return 'call', tamaotch.SOUND
    if k == 'umino':
        from . import umino
        return 'step', umino.SOUND
    return None, None


def survey(pm, path):
    """dict(text=dict(words=[names], english={...}, sizes={name: text}) or None, sound=[jingles] or None)"""
    from . import petsound as PS, pictext as PX, mothra, morino, angel, digimon
    W = bases.words(open(path, 'rb').read()); k = kind(pm); out = dict(text=None, sound=None)
    if k == 'mothra':
        out['text'] = dict(words=[w['name'] for w in mothra.WORDS], english=mothra.ENGLISH,
                           sizes={w['name']: f'{len(PX.span(w))} columns' for w in mothra.WORDS})
    elif k == 'morino':
        out['text'] = dict(words=[n for n, _ in morino.WORDS], english=morino.ENGLISH,
                           sizes={n: f'{len(cs)} cell{"s" if len(cs) > 1 else ""}' for n, cs in morino.WORDS})
    elif k == 'tamaotch':
        from . import tamaotch
        out['text'] = dict(words=[n for n, _ in tamaotch.text_words()], english=tamaotch.text_english(), sizes=dict(tamaotch.text_words()),
                           note='The menu words share their letters in the ROM, so typing one lays out the whole set again: words left empty take the English set, and so does the greeting. ' +
                                'A/B is two lines. A letter used several times costs less room than a new one.')
    elif k == 'digimon' and digimon.words(pm.version):
        ws = digimon.words(pm.version)
        out['text'] = dict(words=[w['name'] for w in ws], english=digimon.english(pm.version),
                           sizes={w['name']: f'{len(w["cols"])} columns' for w in ws})
        if any('pair' in p for p in digimon.PREP.get(pm.version.split(' (')[0], {}).values()):
            out['text']['note'] = 'The two lights words share their columns in this version: type one and the other takes the English word if left empty.'
    eng, cfg = _sound_cfg(pm, path)
    if eng == 'nib': out['sound'] = [dict(j, at=j['at']) for j in PS.nib_survey(W, cfg)]
    elif eng == 'p1': out['sound'] = PS.survey(W, cfg)
    elif eng == 'call': out['sound'] = PS.call_survey(W, cfg)
    elif eng == 'step': out['sound'] = PS.step_survey(W, cfg)
    out['settings'] = settings_survey(pm, W)
    out['secret'] = secret_survey(pm, W)
    return out


def secret_survey(pm, W):
    """dict(current, chars) where a clock secret fits, else None"""
    from . import mdsecret
    k = kind(pm)
    if k in ('mothra', 'digimon') and mdsecret.available(W):
        return dict(current=mdsecret.secret(W), chars=list(range(1, 16)))
    if k == 'tamaotch':
        from . import tamaotch as TO
        return dict(current=TO.clock_secret(W), chars=list(range(1, 15)))
    if k == 'morino':
        from . import morino as MO
        if MO.secret_fits(W): return dict(current=MO.clock_secret(W), chars=list(range(1, 14)), hours=list(range(8, 24)))
    return None


def secret_write(pm, W, sec):
    from . import mdsecret
    k = kind(pm)
    try:
        if k in ('mothra', 'digimon'): return mdsecret.write(W, sec['becomes'], sec['hour'], sec['instead'])
        if k == 'tamaotch':
            from . import tamaotch as TO
            return TO.write_clock_secret(W, sec['becomes'], sec['hour'], sec['instead'])
        if k == 'morino':
            from . import morino as MO
            return MO.write_clock_secret(W, sec['becomes'], sec['hour'], sec['instead'])
    except mdsecret.SecretError as e: raise ExtrasError(str(e))
    except Exception as e:
        if type(e).__name__ in ('TamaOtchError', 'MorinoError'): raise ExtrasError(str(e))
        raise
    raise ExtrasError('no clock secret fits this pet')


def secret_cpu(pm, W, becomes, hour):
    """what the built store makes of character `becomes` with the clock at `hour`, on the kit's CPU"""
    from .cpu6200 import Cpu
    k = kind(pm)
    if k == 'morino':
        from . import morino as MO
        return MO.secret_result(W, becomes, hour)[0]
    c = Cpu(W); sent = 0x0FFE
    c.m[0xEF] = sent >> 8; c.m[0xEE] = sent >> 4 & 0xF; c.m[0xED] = sent & 0xF; c.sp = 0xED; c.a = becomes
    if k == 'tamaotch':
        pmf, h12 = hour >= 12, hour % 12
        c.m[0x106] = h12 % 10; c.m[0x107] = (h12 // 10) | (8 if pmf else 0); c.xp = c.yp = 1; c.x = 0x100
        c.pc, c.np, stop, cell = 0x0A06, 0x0A, 0x0B00, 0x1D8
    else:
        c.m[0x01E] = hour % 12 or 12; c.m[0x01F] = 1 if hour >= 12 else 0
        c.pc, c.np, stop, cell = 0x0D18, 0x0D, None, 0x00B
    for _ in range(80):
        if stop is not None and c.pc == stop: break
        if stop is None and (c.pc >> 8) == 0x0C and c.pc < 0x1000: break
        c.step()
    return c.m[cell]


MORINO_TABLE, MORINO_SLOTS = 0x0C00, 14
MORINO_FIELDS = [('wake_hour', 'wake hour', 0, 23), ('bed_hour', 'bed hour', 0, 23), ('hunger_interval_min', 'hunger drops every (min)', 1, 255),
                 ('happy_interval_min', 'happiness drops every (min)', 1, 255), ('evolution_or_lifespan_min', 'minutes to evolve', 1, 4095)]


def _names(pm, chars):
    nm = getattr(pm, 'NAMES', {}) or {}
    return ', '.join(nm.get(c) or f'character {c}' for c in chars)


def settings_survey(pm, W):
    """dict(fields=[{key, label, kind 'number' | 'time' | 'choice', min, max, options}], rows=[{key, label, values}],
    about) or None"""
    from . import angel, evotime
    k = kind(pm)
    if k in ('mothra', 'digimon'):
        opts = [[n, f'{16 * n + 8}-{16 * n + 15} hours'] for n in range(16)]
        rows = [dict(key=str(g['word']), label=_names(pm, g['chars']), values=dict(n=g['n'])) for g in evotime.groups(W, range(1, 16))]
        return dict(fields=[dict(key='n', label='evolves after', kind='choice', options=opts)], rows=rows,
                    about='The time from arriving to the next evolution. The game adds a few varying hours and minutes; characters on one row share one setting.')
    if k == 'morino':
        rows = []
        for x in angel.settings(W, MORINO_TABLE, MORINO_SLOTS):
            if any(x['slot'] > o for o in x['shared_with']): continue
            rows.append(dict(key=str(x['slot']), label=_names(pm, [x['slot']] + x['shared_with']), values={f: x[f] for f, *_ in MORINO_FIELDS}))
        return dict(fields=[dict(key=f, label=l, kind='number', min=lo, max=hi) for f, l, lo, hi in MORINO_FIELDS], rows=rows,
                    about="Each character's record, copied when it arrives (the Angel's layout).")
    if k == 'tamaotch':
        from . import tamaotch as TO
        rows = [dict(key=str(c), label=_names(pm, [c] + ([c + 9] if 2 <= c <= 5 else [])), values=v) for c, v in TO.settings(W).items()]
        f = [dict(key=a, label=b, kind='time') for a, _, b in TO.SET_FIELDS] + [dict(key='evolve_hours', label='hours to evolve', kind='number', min=1, max=255)]
        return dict(fields=f, rows=rows, about='Each character\'s record, copied when it arrives. The stage is its daily 30-minute show; 11-14 share the records of 2-5.')
    return None


def settings_write(pm, W, edits):
    from . import angel, evotime
    k = kind(pm)
    try:
        if k in ('mothra', 'digimon'):
            return evotime.write(W, {int(r): v['n'] for r, v in edits.items()}, getattr(pm, 'NAMES', {}))
        if k == 'morino':
            W2 = list(W); log = []
            for r, v in edits.items():
                for f, _, lo, hi in MORINO_FIELDS:
                    if f in v and not lo <= int(v[f]) <= hi: raise ExtrasError(f'{_names(pm, [int(r)])}: {f.replace("_", " ")} is {lo}-{hi}')
                W2, lg = angel.write_settings(W2, int(r), v, MORINO_TABLE); log += lg
            return W2, log
        if k == 'tamaotch':
            from . import tamaotch as TO
            return TO.write_settings(W, edits)
    except (evotime.EvoTimeError, angel.AngelError) as e: raise ExtrasError(str(e))
    except Exception as e:
        if type(e).__name__ in ('TamaOtchError', 'MorinoError'): raise ExtrasError(str(e))
        raise
    raise ExtrasError('settings are not mapped for this pet yet')


def settings_checks(pm, out_path, edits, orig_path=None):
    """[(ok, note)]: each edited setting read back from the built ROM through the game's own code (the loader or the
    evolve-time path, run on the kit's CPU), and where the game shows it early, in the emulator"""
    from . import emu
    import tempfile, os
    W = bases.words(open(out_path, 'rb').read()); sv = settings_survey(pm, W); res = []
    # the emulator checks run on the original with only the settings applied, so other edits in the same build (an
    # evolution rule that changes who arrives) do not hide them; the read-back above is on the built ROM itself
    tmp = None
    if orig_path:
        Wo, _ = settings_write(pm, bases.words(open(orig_path, 'rb').read()), edits)
        tmp = tempfile.mktemp(suffix='.bin'); open(tmp, 'wb').write(bytes(b for w in Wo for b in (w >> 8, w & 0xFF)))
    rows = {r['key']: r for r in sv['rows']}
    for r, v in edits.items():
        got = rows.get(str(r), {}).get('values', {})
        bad = [f for f, x in v.items() if str(got.get(f)) != str(x) and not (isinstance(got.get(f), int) and got.get(f) == int(x))]
        res.append((not bad, f'settings, {rows.get(str(r), {}).get("label", r)}: ' + ('read back as set through the game\'s own code.' if not bad else f'{", ".join(bad)} did not read back.')))
    k = kind(pm)
    if k == 'tamaotch' and '1' in {str(r) for r in edits}:
        R = emu.run(tmp or out_path, 320, [], boot=pm.BOOT)['ram'][310]; e = {str(r): v for r, v in edits.items()}['1']
        from . import tamaotch as TO
        ws = TO.record_at(W, 1); ok = all(int(R[0x1C0 + 2 * kk], 16) == W[ws[f][0]] & 0xF for f, kk, _ in TO.SET_FIELDS if f in e)
        res.append((ok, 'settings: the newly hatched character 1 carries them in the emulator.' if ok else 'settings: character 1 did not carry them in the emulator.'))
    if k == 'morino' and {str(r) for r in edits} & {'0', '1'}:
        from . import morino as MR
        R = emu.run(tmp or out_path, 420, [], boot=MR.BOOT)['ram'][410]; t = int(R[0x210], 16) | int(R[0x211], 16) << 4 | int(R[0x212], 16) << 8
        want = rows['0']['values']['evolution_or_lifespan_min']
        ok = want - 5 <= t <= want
        res.append((ok, f'settings: the baby\'s evolution timer starts at {want} minutes in the emulator.' if ok else f'settings: the baby\'s timer reads {t}, expected about {want}.'))
    if k in ('mothra', 'digimon'):
        # character 2 arrives about an hour in (the Mothra at 3,938 s, the Digital Monster at about 4,160 s): the path
        # stores its evolve time then
        from . import evotime
        g = next((g for g in evotime.groups(W, [2]) if 2 in g['chars']), None)
        if g and str(g['word']) in {str(r) for r in edits}:
            R = emu.run(tmp or out_path, 4700, [])['ram'][4600]; hi = int(R[0x04F], 16)
            nm = _names(pm, [2])
            res.append((hi == g['n'] and R[0x00B] == '2', f'settings: {nm} arrives and the game stores {16 * hi + 8}-{16 * hi + 15} hours to evolve (emulator).'))
    if tmp: os.remove(tmp)
    return res


class ExtrasError(Exception):
    pass


def check_text(pm, W, texts):
    """raises ExtrasError when a typed word does not fit"""
    build(pm, W, texts=texts)


def build(pm, W, texts=None, sound=None, path=None, settings=None, secret=None):
    """-> (words, log): typed words, jingle edits, settings and a clock secret written in place"""
    from . import petsound as PS, pictext as PX, mothra, morino, angel, digimon, totext
    k = kind(pm); W2 = list(W); log = []
    if settings: W2, lg = settings_write(pm, W2, settings); log += lg
    if secret: W2, lg = secret_write(pm, W2, secret); log += lg
    try:
        if texts:
            texts = {n: t for n, t in texts.items() if t}
            if k == 'mothra':
                W2, lg = PX.write(W2, mothra.WORDS, PX.translate(W2, mothra.WORDS, texts)); log += lg
            elif k == 'morino':
                cells, glyphs, _ = angel.translate(W2, texts, spec=morino.TEXT)
                W2, lg = angel.write_text(W2, cells, glyphs, spec=morino.TEXT); log += lg
            elif k == 'tamaotch':
                from . import tamaotch
                W2, lg = tamaotch.text_write(W2, texts); log += lg
            elif k == 'digimon' and digimon.words(pm.version):
                ws = digimon.words(pm.version); bad = [n for n in texts if n not in {w['name'] for w in ws}]
                if bad: raise ExtrasError(f'{bad[0]}: not one of this version\'s mapped words')
                texts = digimon.complete(pm.version, texts); W2, lg = digimon.prepare(pm.version, W2, texts); log += lg
                W2, lg = PX.write(W2, ws, PX.translate(W2, ws, texts)); log += lg
            else: raise ExtrasError('typed words are not mapped for this pet yet')
        if sound:
            eng, cfg = _sound_cfg(pm, path)
            ed = {int(a, 16) if isinstance(a, str) else int(a): v for a, v in sound.items()}
            if eng == 'nib': W2, lg = PS.nib_write(W2, cfg, ed); log += lg
            elif eng == 'p1': W2, lg = PS.write(W2, cfg, ed); log += lg
            elif eng == 'call': W2, lg = PS.call_write(W2, cfg, ed); log += lg
            elif eng == 'step': W2, lg = PS.step_write(W2, cfg, ed); log += lg
            else: raise ExtrasError('sound is not mapped for this pet yet')
    except (PX.PicTextError, angel.AngelError, PS.PetSoundError, totext.ToTextError) as e: raise ExtrasError(str(e))
    return W2, log


def checks(pm, orig_path, out_path, texts=None, sound=None, settings=None, secret=None):
    """[(ok, note)] after a build: each typed word seen on screen in the emulator, each edited jingle played, each
    setting read back"""
    from . import petsound as PS, pictext as PX, mothra, morino, angel, digimon
    k = kind(pm); res = settings_checks(pm, out_path, settings, orig_path) if settings else []
    if secret:
        Wb = bases.words(open(out_path, 'rb').read()); c, h, x = int(secret['becomes']), int(secret['hour']), int(secret['instead'])
        at, other = secret_cpu(pm, Wb, c, h), secret_cpu(pm, Wb, c, (h + 1) % 24)
        nm = lambda n: (getattr(pm, 'NAMES', {}) or {}).get(n) or f'character {n}'
        ok = at == x and other == c
        res.append((ok, f'clock secret: {nm(c)} at {h}:00 becomes {nm(at)}, at {(h + 1) % 24}:00 {nm(other)} (the built store run on the kit CPU).'))
    W = bases.words(open(out_path, 'rb').read())
    if texts:
        names = [n for n, t in texts.items() if t]
        if k == 'mothra': seen = PX.check(W, mothra.WORDS, mothra.tour_frames(out_path), names)
        elif k == 'digimon': seen = PX.check(W, digimon.words(pm.version), mothra.tour_frames(out_path), list(digimon.complete(pm.version, dict.fromkeys(names, 'x'))))
        elif k == 'tamaotch':
            from . import tamaotch
            res += tamaotch.text_checks(W, out_path, {n: texts[n] for n in names}); seen = {}
        else: seen = angel.text_check(out_path, names, spec=morino.TEXT)
        for n, s in seen.items():
            res.append((s, f'text "{n}": ' + ('drawn on screen as typed (checked in the emulator, menu tour).' if s else 'not seen on screen as typed in the menu tour.')))
    if sound:
        eng, cfg = _sound_cfg(pm, orig_path)
        ats = sorted(int(a, 16) if isinstance(a, str) else int(a) for a in sound)
        r = PS.nib_check(out_path, cfg, ats) if eng == 'nib' else PS.call_check(out_path, cfg, ats) if eng == 'call' else PS.step_check(out_path, cfg, ats) if eng == 'step' else PS.check(out_path, cfg, ats)
        for at, (ok, got, want) in r.items():
            nm = cfg['jingles'][at][0] if 'jingles' in cfg else cfg.get('names', {}).get(at, f'jingle {at}') if 'count' in cfg else cfg.get('names', {}).get(at, f'jingle {at:04X}')
            res.append((ok, f'sound "{nm}": ' + (f'plays {want} (checked in the emulator).' if ok else f'the emulator played {got}, expected {want}.')))
    return res
