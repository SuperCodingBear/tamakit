#!/usr/bin/env python3
# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Table codecs: decode -> encode must give back every word of every table on every base, the footprints of
different tables must not overlap, and the JSON must survive a save / load."""
import json, os, sys
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, REPO)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import bases_here as H
from tamakit import tables as T
from tamakit.compiler import _scan_roms
found = _scan_roms(os.path.join(REPO, 'roms')); bad = 0
for base in H.bases('P1J', 'P2J', 'P1-EN', 'P1-JPtoEN', 'P2-EN', 'P2-A-JPtoEN', 'P2-B-JPtoEN'):
    W = found[base][0]; owner = {}; line = []
    for name, c in T.CODECS.items():
        try:
            d = json.loads(json.dumps(c.decode(W)))
            out = c.encode(d, W)
            diff = [a for a, w in out.items() if W[a] != w]
            clash = [a for a in out if a in owner]
            for a in out: owner[a] = name
            ok = not diff and not clash
            line.append(f'{name}:{len(out)}' + ('' if ok else f' DIFF {len(diff)} first {diff[:1] and hex(diff[0])} CLASH {clash[:1] and (hex(clash[0]), owner[clash[0]])}'))
        except Exception as e:
            ok = False; line.append(f'{name}: {type(e).__name__} {e}')
        bad += not ok
    print(base, ' '.join(line))
print('TABLES', 'PASS' if not bad else f'FAIL ({bad})'); sys.exit(1 if bad else 0)
