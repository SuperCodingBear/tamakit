#!/usr/bin/env python3
# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Other pets, first step (tamakit/otherpets.py): every known dump is identified and runs; its pictures are found and
the ones on screen counted; a redrawn picture changes only its dots and appears on the edited screens (Umino, Mothra);
refusals. Skipped when no dumps are found (tests/pet_dumps.py)."""
import os, sys, tempfile
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, REPO); sys.path.insert(0, os.path.dirname(__file__))
from tamakit import otherpets as OP, bases
import pet_dumps
ok = []; check = lambda n, c, d='': (ok.append(bool(c)), print(('PASS ' if c else 'FAIL ') + n, d))
dumps = pet_dumps.find()
known = {k: f for k, f in dumps.items() if k in OP.KNOWN}
if not known: print('skipped: no dumps of other pets here (set TAMAKIT_PET_DUMPS)'); print('0/0 other-pet checks (skipped)'); sys.exit(0)
cache = tempfile.mkdtemp(prefix='tkpets_')
for k, f in sorted(known.items(), key=lambda x: OP.KNOWN[x[0]]['id']):
    s = OP.survey(f, cache); n = sum(p['seen'] for p in s['pictures'])
    check(f'{s["id"]}: identified, runs, {len(s["pictures"])} picture-shaped runs, {n} seen on screen', s['id'] == OP.KNOWN[k]['id'] and n >= 8)
for tag in ('9142d58924afe0e1', 'd90e8e2081e1fe44'):         # Umino, Mothra
    if tag not in known: continue
    f = known[tag]; s = OP.survey(f, cache); W = bases.words(open(f, 'rb').read())
    p = max((p for p in s['pictures'] if p['seen']), key=lambda p: len(p['cols']))
    new = [r[::-1] for r in p['rows']]
    W2, log = OP.patch(W, {p['addr']: new})
    changed = [i for i, (a, b) in enumerate(zip(W, W2)) if a != b]
    check(f'{s["id"]}: a mirrored picture changes only its own LBPX/RETD column bytes, opcodes kept',
          changed and all(p['addr'] <= i < p['addr'] + len(p['cols']) and W[i] >> 8 == W2[i] >> 8 for i in changed), f'{len(changed)} words')
    out = os.path.join(cache, s['id'] + '.bin'); open(out, 'wb').write(OP.to_bytes(W2))
    r = OP.check(f, out, {p['addr']: new})
    check(f'{s["id"]}: the new picture is on the edited screens', r['shown'][p['addr']] is not None, f'at {r["shown"][p["addr"]]} s')
f = next(iter(known.values())); W = bases.words(open(f, 'rb').read()); p0 = OP.pictures(W)[0]
rows0 = OP.rows(p0['cols'])
for what, edits in (('not a picture start', {p0['addr'] + 1: rows0}), ('wrong width', {p0['addr']: [r + '.' for r in rows0]})):
    try: OP.patch(W, edits); r = 'patched'
    except OP.PetError as e: r = str(e)
    check(f'refused: {what}', r != 'patched', r[:70])
try: OP.identify(open(os.path.join(REPO, 'roms/P1J.orig.bin'), 'rb').read()); r = 'ok'
except OP.PetError as e: r = str(e)
check('a 12 KB P1 dump is not taken for another pet', r != 'ok', r[:60])
print(f'{sum(ok)}/{len(ok)} other-pet checks pass'); sys.exit(0 if all(ok) else 1)
