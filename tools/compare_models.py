#!/usr/bin/env python3
# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Compare a base's ROM model with its Japanese original: which decoded sections are identical, which routines moved.
usage: python3 tools/compare_models.py REF_map.json OTHER_map.json"""
import json, sys
a, b = (json.load(open(p)) for p in sys.argv[1:3])
for k in a:
    if k in ('file', 'coverage', 'classification', 'routines', 'call_targets_unlabelled', 'ram', 'graphics', 'ui'): continue
    if k == 'sound':
        ja, jb = a[k]['jingles'], b[k]['jingles']
        same = len(ja) == len(jb) and all(x['start'] == y['start'] and x['notes'] == y['notes'] for x, y in zip(ja, jb))
    else: same = json.dumps(a[k], sort_keys=True) == json.dumps(b.get(k), sort_keys=True)
    print(f'  {k:20s} {"identical" if same else "DIFFERS"}')
ra = {r['name']: r for r in a['routines']}; rb = {r['name']: r for r in b['routines']}
moved = [f"{n} {ra[n]['addr']}->{rb[n]['addr']}" for n in ra if n in rb and ra[n]['addr'] != rb[n]['addr']]
print(f'  routines: {len(rb)} of {len(ra)} labelled; moved: {", ".join(moved) or "none"}; not found: {", ".join(n for n in ra if n not in rb) or "none"}')
