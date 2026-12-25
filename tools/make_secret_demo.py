#!/usr/bin/env python3
# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Demo projects for the secret engine on P1J, one per scenario the user described (20 Dec), with STAR (C) and NOVA (D):
A: a rare meal on one of Marutchi's first 3 hunger calls (picked at random), 15 minutes; eaten -> STAR once the pet is
   240 minutes old (4 hours after hatching);
B: mistreated early (2+ care mistakes as baby/child), then a perfect teen stage with no snacks -> NOVA;
C: Tamatchi's evolution comes by day -> STAR, at night (its timer runs out while asleep: it evolves on waking) -> NOVA.
Writes projects/secrets/*.json."""
import json, os, sys
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, REPO); sys.path.insert(0, os.path.join(REPO, 'tools'))
from make_roster_demo import STAR, NOVA, FACES, frames, _scan_roms

W = _scan_roms(os.path.join(REPO, 'roms'))['P1J'][0]
ROSTER = {'use': 'roster', 'params': {'characters': {'C': {'name': 'STAR', 'copy_of': 11, 'frames': frames(W, 11, STAR, FACES['star'])},
                                                     'D': {'name': 'NOVA', 'copy_of': 11, 'frames': frames(W, 11, NOVA, FACES['star'])}}}}
DESIGNS = {
 'P1J_secret_A_rare_meal': ('a rare meal for Marutchi; eaten -> STAR at 4 hours old', {
    'rare_meal': {'from': [2], 'hunger_call': {'pick': 'random', 'of': 3}, 'minutes': 15},
    'secrets': [{'name': 'Rare meal', 'character': 12, 'from': [2, 3, 4], 'trigger': {'type': 'time', 'minutes_alive': 240},
                 'conditions': [{'type': 'rare_meal', 'value': True}]}]}),
 'P1J_secret_B_turnaround': ('mistreated early, then a perfect teen with no snacks -> NOVA', {
    'secrets': [{'name': 'Turnaround', 'character': 13, 'from': [3, 4], 'conditions': [
        {'type': 'care_mistakes', 'during': 'earlier_stages', 'op': '>=', 'value': 2},
        {'type': 'care_mistakes', 'during': 'this_stage', 'op': '==', 'value': 0},
        {'type': 'snacks', 'during': 'this_stage', 'op': '==', 'value': 0}]}]}),
 'P1J_secret_C_day_night': ('Tamatchi evolving by day -> STAR, at night -> NOVA', {
    'secrets': [{'name': 'Day', 'character': 12, 'from': [3], 'conditions': [{'type': 'evolves_at', 'value': 'day'}]},
                {'name': 'Night', 'character': 13, 'from': [3], 'conditions': [{'type': 'evolves_at', 'value': 'night'}]}]}),
}
os.makedirs(os.path.join(REPO, 'projects', 'secrets'), exist_ok=True)
for fn, (title, d) in DESIGNS.items():
    p = {'format': 'tamakit-project/1', 'name': f'P1J: {title}', 'target': 'emulator16', 'inputs': {'base': 'P1J'},
         'modules': [{'use': 'bank1_tables'}, {'use': 'secrets', 'params': d}, {'use': 'rules'}, ROSTER]}
    f = os.path.join(REPO, 'projects', 'secrets', fn + '.json'); json.dump(p, open(f, 'w'), indent=1); print('wrote', os.path.relpath(f, REPO))
