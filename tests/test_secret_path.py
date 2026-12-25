#!/usr/bin/env python3
# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""secret_path (a care condition sends the pet down a set line), in the emulator: the demo (P1J, a perfect baby: no
care mistakes, no snacks -> Marutchi -> Tamatchi -> Maskutchi -> STAR); a snack or a care mistake as a baby gives the
stock line; the same path on P2J; a discipline condition; two paths in one project; refusals in words."""
import copy, json, os, sys
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, REPO)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import bases_here as H
from tamakit.compiler import Compiler
from tamakit import emu, validate, checks
from tamakit.emu import menu

res = []
def rec(name, ok, detail=''): res.append((name, bool(ok), detail)); print('PASS' if ok else 'FAIL', name, '' if ok else f'- {detail}', flush=True)
ROMS = os.path.join(REPO, 'roms'); OUT = os.path.join(REPO, 'build', 'tmp'); os.makedirs(OUT, exist_ok=True)
EV = ['345:05C=5', '380:05C=5', '420:05C=5', '460:05C=5']
def build(p, name):
    c = Compiler(p, ROMS, os.path.join(REPO, 'projects', 'roster')).build(); f = os.path.join(OUT, name + '.bin'); open(f, 'wb').write(c.rom_bytes()); return c, f
def line(f, presses=(), pokes=()):
    R = emu.run(f, 500, list(presses), pokes=list(pokes) + EV)['ram']; return [emu.nib(R[t], 0x5D) for t in (344, 370, 410, 450, 495)]
SNACK = menu(330, 1, ('L', 1), ('M', 2))

demo = json.load(open(os.path.join(REPO, 'projects', 'roster', 'P1J_perfect_baby_STAR.json')))
c, f = build(demo, 'sp_demo'); e = [x['message'][:120] for x in validate.static(c) + checks.run_all(c, f) if x['severity'] == 'error']
rec('demo P1J_perfect_baby_STAR: builds; validator and play checks pass', not e, '; '.join(e))
rec('a perfect baby: baby -> Marutchi -> Tamatchi -> Maskutchi -> STAR (12)', line(f) == [1, 2, 3, 7, 12], line(f))
rec('a baby given one snack: the stock line (Tamatchi -> Mametchi, then no further evolution)', line(f, SNACK)[3] == 5, line(f, SNACK))
rec('a baby with one care mistake: the stock line', line(f, pokes=['340:042=1'])[3] == 5, line(f, pokes=['340:042=1']))
stock = line(os.path.join(ROMS, 'P1J.orig.bin'), SNACK)
rec('the stock ROM with the same snack and evolutions: the same stock line', stock[:4] == line(f, SNACK)[:4], f'{stock} vs {line(f, SNACK)}')

# P2J: the same idea on the other family (character numbers are the P2 ones)
p2 = json.loads(json.dumps(demo)); p2['inputs'] = {'base': 'P2J', 'p1': H.b('P1-EN')}
p2['modules'] = [m for m in json.load(open(os.path.join(REPO, 'projects', 'p2games', 'P2_games_P2J.json')))['modules'] if m['use'] not in ('cards_p2', 'guess_p1')] + [m for m in demo['modules'] if m['use'] in ('secret_path', 'rules', 'roster')]
for m in p2['modules']:
    if m['use'] == 'game_menu': m['params'] = {}
c, f2 = build(p2, 'sp_p2'); e = [x['message'][:120] for x in validate.static(c) + checks.run_all(c, f2) if x['severity'] == 'error']
rec('P2J (HI-LO + SLOTS): builds and passes; a perfect baby follows the path to 12', not e and line(f2) == [1, 2, 3, 7, 12], f'{e} {line(f2)}')

# a discipline condition, and two paths in one project (the second from Marutchi: no discipline mistakes -> 4 -> 9)
p = copy.deepcopy(demo); i = [m['use'] for m in p['modules']].index('rules')
p['modules'].insert(i, {'use': 'secret_path', 'params': {'name': 'well behaved child', 'from': 2, 'conditions': {'discipline_mistakes_max': 0},
                                                          'path': [{'character': 4, 'branch': 5}, {'character': 9, 'branch': 15}]}})
c, f3 = build(p, 'sp_two')
a, b = line(f3, SNACK), line(f3, SNACK, pokes=['375:051=1'])
rec('two paths: a snack as a baby, then a child with no discipline mistakes -> Kuchitamatchi -> Nyorotchi', a[2:4] == [4, 9], a)
rec('two paths: the same child with a discipline mistake -> the stock line', b[2:4] != [4, 9], b)

for bad, words in (({'path': []}, ['path']), ({'from': 0}, ['from']), ({'conditions': {'candy': 0}}, ['unknown condition']),
                   ({'path': [{'character': 13, 'branch': 15}]}, ['roster'])):
    p = copy.deepcopy(demo); sp = next(m for m in p['modules'] if m['use'] == 'secret_path'); sp['params'].update(bad)
    try: Compiler(p, ROMS, REPO).build(); rec(f'refused: {bad}', False, 'built')
    except Exception as ex: rec(f'refused in words: {json.dumps(bad)}', all(w in str(ex) for w in words), str(ex)[:150])
k = sum(1 for r in res if r[1]); print(f'{k}/{len(res)} secret path checks pass')
sys.exit(0 if k == len(res) else 1)
