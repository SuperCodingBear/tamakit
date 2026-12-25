#!/usr/bin/env python3
# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Writes projects/try_these/: one project per new feature, to open in the app (Open), build and play in TamaTool.
Run again after changing it: python3 tools/make_try_these.py"""
import json, os, sys
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, REPO)
from tamakit import game_builder as GB, policy
OUT = os.path.join(REPO, 'projects', 'try_these')

def egg(pattern):           # a 16 x 16 egg outline at columns 10-21, filled with a pattern
    rows = []
    for y in range(16):
        w = [4, 6, 8, 10, 10, 12, 12, 12, 12, 12, 12, 10, 10, 8, 6, 0][y]
        row = ['.'] * 32
        for x in range(16 - w // 2, 16 + w // 2):
            row[x] = '#' if x in (16 - w // 2, 16 + w // 2 - 1) or y in (0, 14) or pattern(x, y) else '.'
        rows.append(''.join(row))
    return rows
SPOTS = egg(lambda x, y: (x + y) % 4 == 0 and 3 < y < 12)
STRIPES = egg(lambda x, y: y % 3 == 0)
STARS = egg(lambda x, y: (x, y) in {(13, 5), (18, 6), (15, 9), (12, 11), (19, 10), (16, 4)})
BASE = ['overlay_repack', 'bank1_tables', 'helpers']

def proj(name, base, modules, about, target='emulator16'):
    if policy.PUBLIC and base == 'P1-EN': base = 'P1-EN-retail'      # the public kit's English P1 is Bandai's retail dump
    return {'format': 'tamakit-project/1', 'name': name, 'about': about, 'target': target, 'inputs': {'base': base}, 'modules': modules}

def eggs_project(base):
    return proj(f'{base} eggs with pictures', base, [{'use': m} for m in BASE] + [
        {'use': 'eggs', 'params': {'eggs': [{'name': 'Spotty', 'baby': 1}, {'name': 'Stripy', 'baby': 1}, {'name': 'Starry', 'baby': 1}, {'name': 'Plain', 'baby': 2}]}},
        {'use': 'scenes', 'params': {'scenes': [{'name': 'spots', 'frames': 1, 'layers': [{'rows': SPOTS}]}, {'name': 'stripes', 'frames': 1, 'layers': [{'rows': STRIPES}]},
                                                {'name': 'stars', 'frames': 1, 'layers': [{'rows': STARS}]}],
                                     'backgrounds': [{'scene': 'spots', 'egg': 'A'}, {'scene': 'stripes', 'egg': 'B'}, {'scene': 'stars', 'egg': 'C'}]}},
        {'use': 'secrets', 'params': {'secrets': [{'name': 'stripy secret', 'character': 11, 'from': [1], 'conditions': [{'type': 'egg', 'value': 'B'}]}]}},
        {'use': 'rules', 'params': {'vars': {}, 'rules': []}}],
        'Four eggs on the egg screen (A = next egg, B = pick it): Spotty, Stripy and Starry have pictures of their own; '
        'Plain is the stock egg and hatches Marutchi. Stripy\'s baby always grows into the secret character 11 at its first evolution.')

def clock_projects():
    marks = [['...', '...', '.#.', '#.#', '.#.', '...', '...', '...'], ['...', '...', '.#.', '###', '.#.', '...', '...', '...']]
    return {
        'P1J_clock_24h_bottom_own_marks': proj('P1J clock: 24-hour, bottom half, own seconds marks', 'P1J',
            [{'use': 'no_lcd_test'}, {'use': 'clock', 'params': {'hours': 24, 'row': 'bottom', 'shift': -1, 'bar': marks}}],
            'The clock screen shows 0-23 in the lower half, one column left, with diamond seconds marks at the top right. 12 KB (original size).', 'real12'),
        'P1-EN_clock_12h_shift_right_no_bar': proj('P1-EN clock: 12-hour moved right, no seconds bar', 'P1-EN',
            [{'use': 'clock', 'params': {'hours': 12, 'shift': 2, 'bar': 'hidden'}}],
            'The time two columns to the right (AM / PM with it), and no seconds bar. 12 KB.', 'real12'),
        'P2J_clock_24h_bottom_no_bar': proj('P2J clock: 24-hour, time at the bottom, no seconds bar', 'P2J',
            [{'use': 'no_lcd_test'}, {'use': 'clock', 'params': {'hours': 24, 'row': 'bottom', 'bar': 'hidden'}}],
            'P2: 0-23 in the lower half, no seconds bar. 12 KB.', 'real12'),
    }

def games_project(base):
    G = [GB.program({'name': 'drops', 'title': 'DROPS', 'shape': 'fall', 'rounds': 10, 'win': 6, 'hits': 3,
                     'pieces': [{'role': 'catch', 'rows': ['...##...', '...##...', '..####..', '.######.', '.######.', '.######.', '..####..', '........']},
                                {'role': 'dodge', 'rows': ['........', '........', '...##...', '..####..', '.######.', '.######.', '########', '########']}]}),
         GB.program({'name': 'hail', 'title': 'HAIL', 'shape': 'fall', 'together': 2, 'gap': 2, 'rounds': 8, 'win': 10, 'hits': 4,
                     'pieces': [{'role': 'dodge', 'rows': ['..####..', '.######.', '########', '########', '.######.', '..####..', '........', '........']}]}),
         GB.program({'name': 'duo', 'title': 'DUO', 'together': 2, 'gap': 3, 'rounds': 6, 'win': 8, 'hits': 4,
                     'pieces': [{'role': 'jump', 'rows': ['........', '........', '...##...', '..####..', '.######.', '.######.', '########', '########']}]})]
    if base.startswith('P2'): G = G[:2]              # P2's second half has less room: the two fall games
    mods = ['no_lcd_test', 'overlay_repack', 'bank1_tables'] + (['overlays_bank1'] if base.startswith('P1') else []) + ['helpers']   # overlays_bank1 before helpers
    return proj(f'{base} built games: fall and two at once', base, [{'use': m} for m in mods] + [
        {'use': 'game_menu', 'params': {'games': [f'MG_{g["name"]}' for g in G], 'names': [g['title'] for g in G]}}] +
        [{'use': 'minigame', 'params': {'program': g}} for g in G],
        'Game menu: DROPS (things fall down three lanes: A left, B right; catch the drops, dodge the rocks), '
        'HAIL (two hailstones at a time, dodge them)' + (' and DUO (two rocks at a time; B jumps)' if len(G) > 2 else '') + '. C quits a game.')

def two_editions_project():
    return proj('P1-EN two editions, eggs with pictures', 'P1-EN', [{'use': m} for m in ['overlay_repack', 'bank1_tables', 'two_eggs', 'helpers']] + [
        {'use': 'scenes', 'params': {'scenes': [{'name': 'spots', 'frames': 1, 'layers': [{'rows': SPOTS}]}, {'name': 'stars', 'frames': 1, 'layers': [{'rows': STARS}]}],
                                     'backgrounds': [{'scene': 'spots', 'egg': 'A'}, {'scene': 'stars', 'egg': 'B'}]}},
        {'use': 'rules', 'params': {'vars': {}, 'rules': []}}],
        'Both English P1 releases in one ROM (needs P1-EN and P1-JPtoEN): egg A (retail English) shows spots, egg B (the translation) shows stars, '
        'on the egg screen and while it incubates.') | {'inputs': {'base': 'P1-EN', 'egg_b': 'P1-JPtoEN'}}


def simon_project(base):
    g = GB.program({'name': 'simon', 'title': 'SIMON', 'shape': 'pattern', 'rounds': 5, 'win': 3})
    return proj(f'{base} built game: SIMON (repeat the marks)', base, [{'use': m} for m in ['no_lcd_test', 'overlay_repack', 'bank1_tables', 'helpers']] + [
        {'use': 'game_menu', 'params': {'games': ['MG_simon'], 'names': ['SIMON']}}, {'use': 'minigame', 'params': {'program': g}}],
        'Game menu: SIMON. The pet shows marks (A left, B middle, C right), one more each round; repeat them with A, B and C. '
        'Five rounds; three won give a happy heart. A wrong key, or none for a while, ends the game.')


def all_projects():
    out = {'P1J_eggs_with_pictures': eggs_project('P1J'), 'P2J_eggs_with_pictures': eggs_project('P2J')}
    if not policy.PUBLIC: out['P1-EN_two_editions_egg_pictures'] = two_editions_project()   # needs two translation ROMs
    out.update(clock_projects())
    out['P1J_built_games_fall_and_two'] = games_project('P1J')
    out['P2J_built_games_fall_and_two'] = games_project('P2J')
    out['P1J_built_game_simon'] = simon_project('P1J'); out['P2J_built_game_simon'] = simon_project('P2J')
    return out

if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True)
    for k, p in all_projects().items():
        json.dump(p, open(os.path.join(OUT, k + '.json'), 'w'), indent=1)
    print(len(all_projects()), 'projects in', OUT)
