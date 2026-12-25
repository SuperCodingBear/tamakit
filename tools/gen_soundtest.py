#!/usr/bin/env python3
# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Write a sound-test game (minigame language) for a project: every stock jingle, then the project's own ones.
The screen shows the jingle's number (01 ...); A = next, B = play, C = leave.
usage: python3 tools/gen_soundtest.py PROJECT.json OUT.json"""
import json, os, sys
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, REPO)
from tamakit import sound as S


def program(project):
    from tamakit.compiler import _scan_roms
    W = _scan_roms(os.path.join(REPO, 'roms'))[project['inputs']['base']][0]
    mods = [e for e in project['modules'] if e['use'] == 'sounds']
    prm = mods[0].get('params', {}) if mods else {}
    own = list(prm.get('jingles') or {})
    items = [f'0x{o:02X}' for o in sorted(S.STOCK)] + own            # stock in page order, then the project's
    reps = S.repeats(W)                                                # counted events play as the game plays them
    rep = {f'0x{o:02X}': reps[e] for o, e in S.STOCK.items() if e in reps}
    rep.update({j: reps[e] for e, j in (prm.get('events') or {}).items() if e in reps and j != 'stock'})
    if len(items) > 99: raise SystemExit('at most 99 jingles')
    play = []
    for t in range(0, len(items), 10):          # by tens, then by ones (smaller than one long chain)
        play.append(['if', ['==', 'tens', t // 10], [['if', ['==', 'ones', k - t], [['sound', items[k]] + ([rep[items[k]]] if items[k] in rep else [])]] for k in range(t, min(t + 10, len(items)))]])
    n = len(items)
    return {
        'name': 'soundtest', 'title': 'SOUND',
        'about': 'Sound test: ' + ', '.join(f'{k + 1:02d} {S.STOCK[int(it, 16)] if it.startswith("0x") else it}' for k, it in enumerate(items)) + '. A next, B play, C leave.',
        'vars': ['tens', 'ones', 'dt', 'du'],
        'start': [
            ['start_checks'], ['set', 'tens', 0], ['set', 'ones', 0], ['clear'], ['intro'], ['idle_reset'],
            ['loop', [
                ['clear'], ['set', 'dt', 'tens'], ['set', 'du', 'ones'], ['add', 'du', 1],      # shown: number + 1
                ['if', ['==', 'du', 10], [['set', 'du', 0], ['add', 'dt', 1]]],
                ['digit', 'dt', 8, 'top'], ['digit', 'du', 16, 'top'],
                ['glyph', 0x27, 0, 'top'], ['present'], ['read_keys'],
                ['if', ['key', 'C'], [['quit']]], ['if', ['idle_over'], [['exit']]],
                ['if', ['key', 'A'], [['beep'], ['idle_reset'], ['add', 'ones', 1],
                                      ['if', ['==', 'ones', 10], [['set', 'ones', 0], ['add', 'tens', 1]]],
                                      ['if', ['and', ['==', 'tens', (n) // 10], ['==', 'ones', n % 10]], [['set', 'tens', 0], ['set', 'ones', 0]]]]],
                ['if', ['key', 'B'], [['idle_reset']] + play + [['wait', 8]]]
            ]]]}


if __name__ == '__main__':
    p = json.load(open(sys.argv[1]))
    prog = program(p)
    json.dump(prog, open(sys.argv[2], 'w'), indent=1); print('wrote', sys.argv[2])
