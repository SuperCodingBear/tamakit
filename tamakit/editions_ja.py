# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""The Japanese builds of English P1, P2 B and English P2, and the rebuilt Japanese P2 A (M13).

Japanese ROM (P1J / P2J) + the edition's differences, worked out on decoded data and applied with the kit's own
modules (a generated project, built at 12 KB like any other):
  - character art (sprites): every character whose poses differ from the Japanese ROM's; on P1 not the egg
    (character 0: a Japanese build gets the Japanese egg); on P2 the egg follows the edition, and P2 A in Japanese
    gets the egg / ghost of P2-A-JPtoEN (the user's choice, for graphic consistency);
  - tables (settings, evolution, char_state, behaviour, movement, animation, overlays) that differ;
  - icon graphics (the food icons 10-13; the other small graphics are letters and digits) that differ;
  - raw graphics words outside the pose tiles and small graphics that differ from the edition's English sibling.
The text system (letters, texts, the code that draws them) stays the Japanese ROM's."""
import json, os, tempfile
from . import editions as E, sprites as SP, tables as T

SIBLING = {'P1-EN': 'P1-JPtoEN', 'P2-A': 'P2-A-JPtoEN', 'P2-B': 'P2-A-JPtoEN', 'P2-EN': 'P2-A-JPtoEN'}
ENGLISH = {'P1-EN': 'P1-EN', 'P2-A': 'P2-A-JPtoEN', 'P2-B': 'P2-B-JPtoEN', 'P2-EN': 'P2-EN'}
TABLES = ('settings', 'evolution', 'char_state', 'behaviour', 'movement', 'animation', 'overlays')


def _layout(rid):
    from . import bases
    return next((v.get('layout', rid) for v in bases.BASES.values() if v['id'] == rid), rid)


def _frames(W): ps = SP.poses(W); return {c: [SP.frame(W, t, b) for t, b in ps[c]] for c in range(12)}


def project(edition, owned):
    """the project that makes the edition in Japanese from the Japanese ROM: (project, japanese words)"""
    fam = E.EDITIONS[edition][0]; jid = E.data()['parents'][fam]
    if jid not in owned: raise E.EditionError(f'{E.EDITIONS[edition][1]} in Japanese needs your Japanese {fam} ROM ({jid}): its letters and texts are Bandai\'s')
    eng = E.exact((edition, 'en'), owned) if (edition, 'en') in E.EXACT else ENGLISH[edition]       # English P1: retail or P1-EN
    J = owned[jid]; En = E.rebuild(eng, owned); Sib = E.rebuild(SIBLING[edition], owned)
    fj, fe = _frames(J), _frames(En)
    chars = {}
    for c in range(12):
        if fam == 'P1' and c == 0: continue                     # P1: a Japanese build keeps the Japanese egg
        if fe[c] != fj[c]:
            if len(fe[c]) != len(fj[c]): raise E.EditionError(f'character {c} has a different number of poses in {eng}')
            chars[f'{c:X}'] = {'frames': fe[c]}
    tabs = {}
    for n in TABLES:
        te = T.CODECS[n].decode(En)
        if te != T.CODECS[n].decode(J): tabs[n] = te
    gj, ge = T.CODECS['glyphs'].decode(J)['glyphs'], T.CODECS['glyphs'].decode(En)['glyphs']
    icons = {0x10, 0x11, 0x12, 0x13}             # the food icons (checked by eye on every base); the rest are letters and digits
    gl = {f'{i:02X}': ge[f'{i:02X}'] for i in sorted(icons) if f'{i:02X}' in ge and ge[f'{i:02X}'] != gj[f'{i:02X}']}
    if gl: g = T.CODECS['glyphs'].decode(J); g['glyphs'].update(gl); tabs['glyphs'] = g
    # raw graphics words: class G (from the layout's word map), outside the pose tiles and the small graphics
    wc = ''.join(json.load(open(os.path.join(os.path.dirname(__file__), 'data', 'word_class.json')))[_layout(eng)])
    tiles_end = 0x1000 + 16 * (max((c & 0x7F) + 3 for ps in SP.poses(En).values() for pair in ps for c in pair if c & 0x7F != 0x7F) + 1)
    raw = {f'0x{a:04X}': [f'{J[a]:03X}', f'{En[a]:03X}'] for a in range(0x1000, 0x1800)
           if wc[a] == 'G' and not (0x1000 <= a < tiles_end) and not (0x1600 <= a < 0x1800) and En[a] != Sib[a] and En[a] != J[a]}
    mods = []
    if chars: mods.append({'use': 'sprites', 'params': {'characters': chars}})
    if tabs: mods.append({'use': 'tables', 'params': tabs})
    if raw: mods.append({'use': 'raw_words', 'params': {'words': raw, 'why': f'{edition} graphics'}})
    p = {'format': 'tamakit-project/1', 'name': f'{edition} in Japanese', 'target': 'real12', 'inputs': {'base': jid}, 'modules': mods}
    return p, J


def build(edition, owned):
    from .compiler import Compiler
    p, J = project(edition, owned)
    with tempfile.TemporaryDirectory() as d:
        for rid, W in owned.items():
            open(os.path.join(d, rid + '.bin'), 'wb').write(bytes(b for w in W for b in (w >> 8, w & 0xFF)))
        c = Compiler(p, d, d).build()
        if not c.report()['size']['fits_real_hardware']: raise E.EditionError(f'{edition} in Japanese does not fit 12 KB')
        out = c.rom_bytes()
    return [(out[2 * i] & 0xF) << 8 | out[2 * i + 1] for i in range(len(out) // 2)]
