#!/usr/bin/env python3
# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""ROM files in other layouts (bytes swapped, padded to 16 KB, packed 12-bit) are recognised only when they decode to
an exact known dump; anything else is listed with the reason, in the app (info.skipped) and by identify."""
import os, shutil, sys, tempfile
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, REPO)
from tamakit import bases
from tamakit.compiler import _scan_roms, SKIPPED
from tamakit.gui.server import App
res = []
def check(name, ok, detail=''): res.append((name, bool(ok), detail))
src = open(os.path.join(REPO, 'roms', 'P1J.orig.bin'), 'rb').read()
sw = lambda d: bytes(b for i in range(0, len(d), 2) for b in (d[i + 1], d[i]))
def pack(d, low=False):
    w = [d[2 * i] << 8 | d[2 * i + 1] for i in range(len(d) // 2)]; out = bytearray()
    for i in range(0, len(w), 2):
        a, b = w[i], w[i + 1]
        out += bytes((a & 0xFF, (b & 0xF) << 4 | a >> 8, b >> 4)) if low else bytes((a >> 4, (a & 0xF) << 4 | b >> 8, b & 0xFF))
    return bytes(out)
pad = src + b'\x0f\xff' * (bases.WORDS_EMU - bases.WORDS_HW)
cases = {'ROM.bin': src, 'swapped.bin': sw(src), 'padded.bin': pad, 'padded_swapped.bin': sw(pad), 'packed.bin': pack(src), 'packed_low.bin': pack(src, True)}
for name, data in cases.items():
    d = tempfile.mkdtemp(); open(os.path.join(d, name), 'wb').write(data)
    f = _scan_roms(d); idn = bases.identify(os.path.join(d, name))
    check(f'{name}: recognised as P1J with the same words', 'P1J' in f and f['P1J'][0] == bases.words(src), str(list(f)))
    check(f'{name}: identify says P1J', idn.get('id') == 'P1J', idn.get('kind'))
bad = bytearray(src); bad[100] ^= 1
d = tempfile.mkdtemp()
open(os.path.join(d, 'ROM.bin'), 'wb').write(bytes(bad)); open(os.path.join(d, 'small.bin'), 'wb').write(b'\0' * 4000)
open(os.path.join(d, 'notes.txt'), 'w').write('hi')
f = _scan_roms(d); sk = dict(SKIPPED)
check('a changed byte is not recognised (exact dumps only)', not f)
check('it is listed: right size, not a known dump', any(w in sk.get('ROM.bin', '') for w in ('not one of the dumps', "not one of Bandai's own dumps")), sk.get('ROM.bin'))
check('a wrong size is listed with the sizes expected', '12,288' in sk.get('small.bin', ''), sk.get('small.bin'))
check('text files are not listed', 'notes.txt' not in sk)
app = App(tempfile.mkdtemp(), d); info = app.info()
check('the app reports the skipped files', {x['file'] for x in info['skipped']} == {'ROM.bin', 'small.bin'}, str(info['skipped']))
shutil.copy(os.path.join(REPO, 'roms', 'P2J.orig.bin'), os.path.join(d, 'P2.bin'))
info = app.rescan()
check('Look again (rescan) finds a ROM added later', [r['id'] for r in info['roms']] == ['P2J'], str(info['roms']))
for x in res: print(('PASS' if x[1] else 'FAIL'), x[0], ('' if x[1] else '- ' + str(x[2])))
k = sum(1 for x in res if x[1]); print(f'{k}/{len(res)} ROM layout checks pass'); sys.exit(0 if k == len(res) else 1)
