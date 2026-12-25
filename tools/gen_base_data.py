#!/usr/bin/env python3
# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Write tamakit/data/free_space.json (unused NOP7 runs) and tamakit/data/word_class.json (what each word of each
base is: C code, J jump-table entry, D data reached by JPBA, d data never reached, G graphics, F free, u unreached
code), from the research models. Classes and addresses only, no ROM content. usage: python3 tools/gen_base_data.py"""
import json, os
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODELS = {}
for b in ('P1J', 'P2J', 'P1-EN', 'P1-JPtoEN', 'P2-EN', 'P2-A-JPtoEN', 'P2-B-JPtoEN'): MODELS[b] = os.path.join(REPO, 'build', 'research', b, 'map.json')
out = {'_note': 'unused NOP7 runs per base, from each base research model (classification.free_space); inclusive ranges'}
for b, p in MODELS.items():
    m = json.load(open(p)); out[b] = [[r['from'], r['to']] for r in m['classification']['free_space']]
json.dump(out, open(os.path.join(REPO, 'tamakit', 'data', 'free_space.json'), 'w'), indent=1)
wc = {'_note': 'per-word class letters: C code, J jump-table entry, D data via JPBA, d data never reached, G graphics, F free, u unreached code'}
for b, p in MODELS.items(): wc[b] = json.load(open(p))['classification']['per_word']
json.dump(wc, open(os.path.join(REPO, 'tamakit', 'data', 'word_class.json'), 'w'))
rt = {'_note': 'addresses of named routines per base, from the research models'}
for b, p in MODELS.items(): rt[b] = {r['name']: r['addr'] for r in json.load(open(p))['routines']}
json.dump(rt, open(os.path.join(REPO, 'tamakit', 'data', 'routines.json'), 'w'), indent=0)
print({b: sum(int(t, 16) - int(f, 16) + 1 for f, t in v) for b, v in out.items() if b[0] != '_'})
