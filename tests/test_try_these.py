#!/usr/bin/env python3
# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""projects/try_these (the projects to play in TamaTool): each one is what tools/make_try_these.py writes, builds,
fits its target (12 KB ones fit the original size) and passes the validator and play checks."""
import json, os, sys, glob
from concurrent.futures import ProcessPoolExecutor
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, REPO); sys.path.insert(0, os.path.join(REPO, 'tools'))
from tamakit.compiler import Compiler
from tamakit import validate, checks
import make_try_these as MT
ROMS = os.path.join(REPO, 'roms'); OUT = os.path.join(REPO, 'build', 'tmp'); os.makedirs(OUT, exist_ok=True)
DIR = os.path.join(REPO, 'projects', 'try_these')

def one(fn):
    p = json.load(open(fn)); k = os.path.basename(fn)[:-5]
    try: c = Compiler(p, ROMS, DIR).build()
    except Exception as ex: return k, [str(ex)[:160]], False
    f = os.path.join(OUT, f'try_{k}.bin'); open(f, 'wb').write(c.rom_bytes())
    e = [x['message'][:100] for x in validate.static(c) + checks.run_all(c, f) if x['severity'] == 'error']
    fits = c.report()['size']['fits_real_hardware'] if p['target'] == 'real12' else True
    return k, e, fits

if __name__ == '__main__':
    res = []
    files = sorted(glob.glob(os.path.join(DIR, '*.json')))
    want = MT.all_projects()
    res.append(('the files are what tools/make_try_these.py writes', {os.path.basename(f)[:-5]: json.load(open(f)) for f in files} == json.loads(json.dumps(want)), ''))
    with ProcessPoolExecutor(2) as ex:
        for k, e, fits in ex.map(one, files):
            res.append((f'{k}: builds, fits its size, validator and play checks pass', not e and fits, (e, fits)))
    for n, ok, why in res: print(('PASS ' if ok else 'FAIL ') + n + ('' if ok else f'  - {why}'))
    k = sum(ok for _, ok, _ in res); print(f'{k}/{len(res)} try-these project checks pass'); sys.exit(0 if k == len(res) else 1)
