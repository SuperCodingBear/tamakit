#!/usr/bin/env python3
# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""The evolution table when the edited rules no longer fit the game's own table (21 rules, all used): the build
moves the reader and the rules to a page with room, frees page 0D's old table, and pets follow the new rules in the
emulator. Also the room report the app shows before a build, and its plain-word problems."""
import copy, os, sys
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, REPO)
from tamakit.compiler import Compiler, BuildError
from tamakit import bases, tables as T, validate, checks, emu
from tamakit.emu import nib
ROMS = os.path.join(REPO, 'roms'); OUT = os.path.join(REPO, 'build', 'tmp'); os.makedirs(OUT, exist_ok=True)
EVO = lambda t: [f'{t}:210=0', f'{t}:211=0', f'{t}:212=0']
res = []
def rec(n, ok, d=''): res.append((n, bool(ok), d))
C = T.CODECS['evolution']
for base in ('P1J', 'P2J'):
    W = bases.words(open(os.path.join(ROMS, base + '.orig.bin'), 'rb').read())
    stock = C.decode(W); L = C.layout(stock, W)
    rec(f'{base}: the stock table is full: 21 rules in 42 words, no problems', L['room'] == 42 and L['need'] == 42 and L['fits'] and not L['problems'], L)
    # a new branch 7 for the good-discipline teen (character 3): no care mistakes -> 6, else -> 8
    d = copy.deepcopy(stock)
    d['branches'][1]['entries'][3]['next_branch'] = 7
    d['branches'].append({'branch': 7, 'entries': [{'min_care_mistakes': 1, 'min_discipline_mistakes': 0, 'next_branch': 15, 'character': 8},
                                                   {'min_care_mistakes': 0, 'min_discipline_mistakes': 0, 'next_branch': 15, 'character': 6}]})
    L = C.layout(d, W)
    rec(f'{base}: with a new branch it needs 46 words: does not fit in place, no problems', L['need'] == 46 and not L['fits'] and not L['problems'], L)
    p = {'format': 'tamakit-project/1', 'name': 'evo', 'target': 'real12', 'inputs': {'base': base}, 'modules': [{'use': 'tables', 'params': {'evolution': d}}]}
    from tamakit import room as RM
    try: Compiler(p, ROMS, REPO).build(); rec(f'{base}: plain 12 KB: builds (room enough here)', True)
    except BuildError as x:
        ex = RM.explain(x, p)
        rec(f'{base}: plain 12 KB (almost no free room): refused in plain words with the one-click fixes', ex['title'] == 'Not enough room' and any((t.get('action') or {}).get('add') == 'no_lcd_test' for t in ex['todo']) and 'words short' in ex['what'] or 'not all together' in ex['what'], ex)
    p16 = dict(p, target='emulator16', modules=[{'use': 'tables', 'params': {'evolution': d}}, {'use': 'bank1_tables'}])
    c16 = Compiler(p16, ROMS, REPO).build(); f16 = os.path.join(OUT, f'evo_room16_{base}.bin'); open(f16, 'wb').write(c16.rom_bytes())
    R = emu.run(f16, 460, [], pokes=EVO(350) + ['378:042=0', '378:051=0'] + EVO(380) + EVO(420))['ram']
    rec(f'{base}: 16 KB with bank1_tables: the new branch still works (teen 3 -> branch 7 -> 6)', nib(R[455], 0x5D) == 6, [nib(R[t], 0x5D) for t in (349, 375, 415, 455)])
    p['modules'] = [{'use': 'no_lcd_test'}] + p['modules']                 # frees about 65 words of bank 0
    c = Compiler(p, ROMS, REPO).build(); f = os.path.join(OUT, f'evo_room_{base}.bin'); open(f, 'wb').write(c.rom_bytes())
    e = [x['message'][:140] for x in validate.static(c) + checks.run_all(c, f) if x['severity'] == 'error']
    rec(f'{base}: with no_lcd_test it builds (12 KB) and passes the static and play checks', not e, e)
    rec(f'{base}: the note says how the table was rewritten', any('rewritten in page 0D' in n for m, n in c.notes), [n for m, n in c.notes if m == 'tables'])
    for k, (pk, want) in {'teen 3 with no care mistakes -> new branch 7 -> 6': (EVO(350) + ['378:042=0', '378:051=0'] + EVO(380) + EVO(420), 6),
                          'teen 3 with 2 care mistakes on branch 7 -> 8': (EVO(350) + ['378:042=0', '378:051=0'] + EVO(380) + ['400:042=2'] + EVO(420), 8),
                          'teen 4 (3 care mistakes as a child) -> stock branch 4/5': (EVO(350) + ['378:042=3'] + EVO(380) + ['400:042=0'] + EVO(420), None)}.items():
        R = emu.run(f, 460, [], pokes=pk)['ram']; ch = [nib(R[t], 0x5D) for t in (349, 375, 415, 455)]
        ok = ch[-1] == want if want is not None else ch[2] == 4 and ch[-1] in (8, 9, 10)
        rec(f'{base}: {k}', ok, f'characters {ch}, branch {nib(R[455], 0x50)}')
    # plain-word problems
    bad = copy.deepcopy(stock); bad['branches'][5]['entries'] = [{'min_care_mistakes': 0, 'min_discipline_mistakes': 0, 'next_branch': 15, 'character': 9}] * 7
    rec(f'{base}: 7 rules in a branch: refused in words (6 at most)', any('a branch can hold 6' in q for q in C.layout(bad, W)['problems']))
    bad = copy.deepcopy(stock); bad['branches'][4]['entries'][-1]['min_discipline_mistakes'] = 1
    rec(f'{base}: no catch-all last rule: refused in words', any('every pet matches one' in q for q in C.layout(bad, W)['problems']))
    bad = copy.deepcopy(stock); bad['branches'][2]['entries'].insert(0, {'min_care_mistakes': 0, 'min_discipline_mistakes': 0, 'next_branch': 15, 'character': 5})
    rec(f'{base}: a rule that hides the ones below it: named', sum('can never be reached' in q for q in C.layout(bad, W)['problems']) == 6)
for n, ok, d in res: print('PASS' if ok else 'FAIL', n, '' if ok else d)
k = sum(o for _, o, _ in res); print(f'{k}/{len(res)} evolution room checks pass'); sys.exit(0 if k == len(res) else 1)
