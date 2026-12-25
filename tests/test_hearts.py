#!/usr/bin/env python3
# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Hearts lost and given back (secret conditions hearts_answered / hearts_ignored), in the emulator with real meals
and snacks from the food menu: a heart that drops and is given back by care counts as answered; a second heart lost
before the first is given back counts as ignored; controls without the care (or without the drop) stay stock."""
import os, sys
from concurrent.futures import ProcessPoolExecutor
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, REPO)
from tamakit.compiler import Compiler
from tamakit import emu
from tamakit.emu import nib, menu
ROMS = os.path.join(REPO, 'roms'); OUT = os.path.join(REPO, 'build', 'tmp'); os.makedirs(OUT, exist_ok=True)
EVO = lambda t: [f'{t}:210=0', f'{t}:211=0', f'{t}:212=0']
BASE = EVO(350) + ['360:040=F', '361:041=F']                        # a child with full hearts
MEAL = menu(400, 1, ('M', 1.5), ('R', 3), ('R', 1))                 # food icon, meal, back out
SNACK = menu(400, 1, ('L', 1.5), ('M', 1), ('R', 3), ('R', 1))      # food icon, snack, back out
def ha(meter, heart): return [{'type': 'hearts_answered', 'meter': meter, 'heart': heart, 'during': 'this_stage', 'op': '>=', 'value': 1}]
def hi(meter): return [{'type': 'hearts_ignored', 'meter': meter, 'heart': 'any', 'during': 'this_stage', 'op': '>=', 'value': 1}]
CASES = [  # base, conditions, pokes, presses, secret expected, what
    ('P1J', ha('hunger', 4), ['390:040=C'], MEAL, True, 'hunger heart 4 lost, a meal given -> secret'),
    ('P1J', ha('hunger', 4), ['390:040=C'], [], False, 'hunger heart 4 lost, nothing given -> stock'),
    ('P1J', ha('hunger', 4), [], MEAL, False, 'no heart lost, a meal anyway -> stock'),
    ('P1J', ha('hunger', 3), ['388:040=C', '390:040=8'], MEAL, True, 'hearts 4 and 3 lost, a meal gives back heart 3 -> "heart 3" secret'),
    ('P1J', ha('hunger', 4), ['388:040=C', '390:040=8'], MEAL, False, '...the same for a "heart 4" secret -> stock (heart 3 was the one given back)'),
    ('P1J', ha('happy', 'any'), ['390:041=C'], SNACK, True, 'a happy heart lost, a snack given -> secret'),
    ('P1J', ha('happy', 'any'), ['390:041=C'], MEAL, False, 'a happy heart lost, a meal given (not what it needed) -> stock'),
    ('P1J', hi('any'), ['385:040=C', '395:040=8'], [], True, 'two hunger hearts lost with no care between -> "ignored" secret'),
    ('P1J', hi('any'), ['385:040=C'], MEAL, False, 'one lost and given back -> stock'),
    ('P2J', ha('hunger', 'any'), ['390:040=C'], MEAL, True, 'P2J: a hunger heart lost, a meal given -> secret'),
    ('P2J', ha('hunger', 'any'), ['390:040=C'], [], False, 'P2J: lost, nothing given -> stock'),
]
def job(case):
    base, conds, pk, pr, want, what = case
    d = {'secrets': [{'character': 11, 'from': [2], 'conditions': conds}]}
    p = {'format': 'tamakit-project/1', 'name': 't', 'target': 'emulator16', 'inputs': {'base': base}, 'modules': [{'use': 'bank1_tables'}, {'use': 'secrets', 'params': d}, {'use': 'rules'}]}
    c = Compiler(p, ROMS, REPO).build(); f = os.path.join(OUT, f'hearts_{base}_{abs(hash(str(conds))) % 10**8}.bin'); open(f, 'wb').write(c.rom_bytes())
    R = emu.run(f, 520, pr, pokes=BASE + pk + EVO(440))['ram']; ch = nib(R[515], 0x5D)
    return (f'{base}: {what} (ends as {ch})', (ch == 11) == want and ch != 0, '')
if __name__ == '__main__':
    with ProcessPoolExecutor(2) as ex: res = list(ex.map(job, CASES))
    for n, ok, why in res: print(('PASS ' if ok else 'FAIL ') + n)
    k = sum(ok for _, ok, _ in res); print(f'{k}/{len(res)} hearts checks pass'); sys.exit(0 if k == len(res) else 1)
