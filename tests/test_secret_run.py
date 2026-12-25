#!/usr/bin/env python3
# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Watch it happen (tamakit/secret_run.py): for each kind of secret condition, the planned run meets it by itself and
the pet becomes the secret in the emulator; the same run without the condition writes (only the jump and the
evolution) does not. Button codes are proven by real presses only."""
import os, sys, copy
from concurrent.futures import ProcessPoolExecutor
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, REPO)
from tamakit.compiler import Compiler
from tamakit import secret_run as SR, emu, tables as T, bases
from tamakit.emu import nib
ROMS = os.path.join(REPO, 'roms'); OUT = os.path.join(REPO, 'build', 'tmp'); os.makedirs(OUT, exist_ok=True)
FILES = {'P1J': 'P1J.orig.bin', 'P2J': 'P2J.orig.bin'}
C = lambda t, **k: dict(type=t, **k)
CASES = [
    ('P1J', 'meals >= 3 as a child', {'from': [2], 'conditions': [C('meals', during='this_stage', op='>=', value=3)]}),
    ('P1J', 'no care mistakes + discipline 100% as a teen', {'from': [4], 'conditions': [C('care_mistakes', during='this_stage', op='==', value=0), C('discipline_meter', op='>=', value=4)]}),
    ('P1J', 'more games than snacks, at most 2 care mistakes in its life', {'from': [2], 'conditions': [C('prefers', value='games_over_snacks'), C('care_mistakes', during='whole_life', op='<=', value=2)]}),
    ('P1J', 'button code A B C A on the egg', {'from': [1], 'conditions': [C('button_code', code='ABCA', during='egg')]}),
    ('P1J', 'button code A B B as a child', {'from': [2], 'conditions': [C('button_code', code='ABB', during='this_stage')]}),
    ('P1J', 'sick when it evolves', {'from': [2], 'conditions': [C('sick_now', value=True)]}),
    ('P1J', 'weight >= 20', {'from': [2], 'conditions': [C('weight', op='>=', value=20)]}),
    ('P1J', 'evolves at night', {'from': [2], 'conditions': [C('evolves_at', value='night')]}),
    ('P1J', 'full hunger, at most 1 happy heart', {'from': [3], 'conditions': [C('hunger_hearts', op='==', value=4), C('happy_hearts', op='<=', value=1)]}),
    ('P1J', 'scoldings, clean-ups and games', {'from': [2], 'conditions': [C('scoldings', during='this_stage', op='>=', value=2), C('cleanings', during='whole_life', op='>=', value=1), C('games', during='this_stage', op='>=', value=5)]}),
    ('P1J', 'timed: 200 minutes alive', {'from': [2], 'trigger': {'type': 'time', 'minutes_alive': 200}, 'conditions': []}),
    ('P2J', 'Tongaritchi 2 (branch 3) with at least 2 care mistakes in this stage', {'from': [{'character': 3, 'branch': 3}], 'conditions': [C('care_mistakes', during='this_stage', op='>=', value=2)]}),
    ('P1J', 'an adult (Mametchi) after 120 minutes as it', {'from': [5], 'trigger': {'type': 'time', 'minutes_in_stage': 120}, 'conditions': []}),
    ('P1J', 'two hunger hearts given back by care as a child', {'from': [2], 'conditions': [C('hearts_answered', meter='hunger', heart='any', during='this_stage', op='>=', value=2)]}),
    ('P1J', 'no hearts ignored and at least one happy heart given back', {'from': [3], 'conditions': [C('hearts_ignored', meter='any', heart='any', during='whole_life', op='==', value=0), C('hearts_answered', meter='happy', heart='any', during='this_stage', op='>=', value=1)]}),
    ('P2J', 'snacks >= 4 as a baby', {'from': [1], 'conditions': [C('snacks', during='this_stage', op='>=', value=4)]}),
]

def job(case):
    base, name, sec = case; sec = dict(sec, character=11)
    W = bases.words(open(os.path.join(ROMS, FILES[base]), 'rb').read()); evo = T.CODECS['evolution'].decode(W)
    design = {'secrets': [sec]}
    p = {'format': 'tamakit-project/1', 'name': 't', 'target': 'emulator16', 'inputs': {'base': base},
         'modules': [{'use': 'bank1_tables'}, {'use': 'secrets', 'params': design}, {'use': 'rules'}]}
    c = Compiler(p, ROMS, REPO).build(); f = os.path.join(OUT, f'srun_{base}_{abs(hash(name)) % 10**8}.bin'); open(f, 'wb').write(c.rom_bytes())
    notes = c.report()['notes']
    P = SR.plan(design, 0, notes, evo)
    end = nib(emu.run(f, P['secs'], P['presses'], pokes=P['pokes'])['ram'][P['secs'] - 1], 0x5D)
    bare = copy.deepcopy(design); bare['secrets'][0]['conditions'] = [x for x in sec.get('conditions') or [] if x['type'] == 'button_code']
    bare['secrets'][0].pop('trigger', None)
    Q = SR.plan(bare, 0, notes, evo); Q['presses'] = []          # the control: no writes and no presses
    ctl = nib(emu.run(f, Q['secs'], [], pokes=Q['pokes'])['ram'][Q['secs'] - 1], 0x5D)
    return (f'{base}: {name}: the run makes it the secret ({end}); without the condition writes it does not ({ctl})', end == 11 and ctl != 11, '; '.join(P['steps']))

if __name__ == '__main__':
    with ProcessPoolExecutor(2) as ex: res = list(ex.map(job, CASES))
    try: SR.plan({'secrets': [{'character': 11, 'from': [9], 'conditions': []}]}, 0, [], {'branches': [{'branch': 0, 'entries': [{'character': 2, 'next_branch': 0, 'min_care_mistakes': 0, 'min_discipline_mistakes': 0}]}]}); refused = ''
    except SR.RunError as e: refused = str(e)
    res.append(('a secret from a character the table never makes is refused in words', 'not made by the evolution table' in refused, refused))
    for n, ok, why in res: print(('PASS ' if ok else 'FAIL ') + n + ('' if ok else f'  - {why}'))
    k = sum(ok for _, ok, _ in res); print(f'{k}/{len(res)} watch-it-happen checks pass'); sys.exit(0 if k == len(res) else 1)
