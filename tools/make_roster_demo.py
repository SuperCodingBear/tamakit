#!/usr/bin/env python3
# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Writes the roster demo projects (projects/roster/): two original characters, drawn here (no Bandai art):
  C "STAR"  - a second secret, the way the stock secret works (an adult that evolves once more): on the secret's
              branch (6), a pet with 1 or more discipline mistakes becomes STAR, a perfect one the stock secret;
  D "PUFF"  - an alternate adult: on branch 5 (the child that grew up with 3+ care mistakes), 6+ discipline
              mistakes now give PUFF instead of character 10.
The evolution table has no spare room (42 words), so STAR's entry takes the room of one stock entry: on branch 2,
1 discipline mistake no longer gives character 6 (it gives 5, like 0). Edit any of this in the app (Tables, Evolution).
Each new character keeps the moves and settings of the stock character it starts from (copy_of), and gets its own
art with one picture per pose, chosen by the states that pose is shown in (asleep, eating, happy, refusing, sick).
usage: python3 tools/make_roster_demo.py"""
import json, os, sys
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, REPO)
from tamakit.compiler import _scan_roms
from tamakit import sprites as S, tables as T

def mirror_half(rows8): return [r + r[::-1] for r in rows8]
STAR = mirror_half(['.......#', '......#.', '......#.', '.....#..', '######..', '#.......', '.#......', '..#.....',
                    '...#....', '...#....', '..#.....', '..#.....', '.#.....#', '#....##.', '#..##...', '###.....'])
PUFF = mirror_half(['........', '..##....', '.#..#...', '.#...###', '.#......', '#.......', '#.......', '#.......',
                    '#.......', '#.......', '#.......', '.#......', '.#......', '..##....', '....####', '........'])
NOVA = [list(r) for r in STAR]                  # STAR's body with rays at the top: only the top halves differ, so it is cheap
for y, x in ((0, 4), (1, 5), (0, 11), (1, 10), (2, 2), (2, 13)): NOVA[y][x] = '#'
NOVA = [''.join(r) for r in NOVA]
FACES = {   # (eye row, left eye col, mouth row) per body
    'star': (6, 5, 9), 'puff': (6, 4, 10)}

def draw(body, kind, face, mirror=False):
    g = [list(r) for r in body]; er, ec, mr = face; ec2 = 15 - ec
    def put(y, x): g[y][x] = '#'
    eyes_open = lambda: [put(er, ec), put(er + 1, ec), put(er, ec2), put(er + 1, ec2)]
    if kind in ('idle', 'eat_open', 'eat_closed', 'surprised'): eyes_open()
    if kind in ('blink', 'asleep'): [put(er + 1, ec - 1), put(er + 1, ec), put(er + 1, ec2), put(er + 1, ec2 + 1)]
    if kind == 'happy': [put(er + 1, ec - 1), put(er, ec), put(er + 1, ec + 1), put(er + 1, ec2 - 1), put(er, ec2), put(er + 1, ec2 + 1)]
    if kind == 'no': [put(er, ec - 1), put(er + 1, ec), put(er, ec2 + 1), put(er + 1, ec2)]
    if kind == 'sick': [put(er, ec), put(er + 1, ec - 1), put(er, ec2), put(er + 1, ec2 + 1)]
    m = {'idle': [(mr, 7), (mr, 8)], 'blink': [(mr, 7), (mr, 8)], 'asleep': [(mr, 7)],
         'eat_open': [(mr, 6), (mr, 7), (mr, 8), (mr, 9), (mr + 1, 6), (mr + 1, 9), (mr + 2, 7), (mr + 2, 8)],
         'eat_closed': [(mr + 1, 6), (mr + 1, 7), (mr + 1, 8), (mr + 1, 9)],
         'happy': [(mr, 5), (mr + 1, 6), (mr + 1, 7), (mr + 1, 8), (mr + 1, 9), (mr, 10)],
         'no': [(mr + 1, 6), (mr + 1, 7), (mr + 1, 8), (mr + 1, 9)],
         'sick': [(mr + 1, 5), (mr, 6), (mr, 7), (mr, 8), (mr, 9), (mr + 1, 10)],
         'surprised': [(mr, 7), (mr, 8), (mr + 1, 6), (mr + 1, 9), (mr + 2, 7), (mr + 2, 8)]}[kind]
    for y, x in m: put(y, x)
    rows = [''.join(r) for r in g]
    return [r[::-1] for r in rows] if mirror else rows

def kinds_for(W, c):
    """a picture kind for each pose of stock character c, from the states that show it (char_state: A low, B high)"""
    ps = S.poses(W)[c]; cs = T.CODECS['char_state'].decode(W)['grid'][f'{c:X}']
    seen = {i: [] for i in range(len(ps))}
    for s, v in cs.items():
        b = int(v, 16); seen[b & 0xF].append((int(s, 16), 'A')); seen[b >> 4].append((int(s, 16), 'B'))
    out = []
    for i in range(len(ps)):
        st = seen.get(i, [])
        S_ = {s for s, _ in st}
        if 3 in S_: k = 'asleep'
        elif 6 in S_: k = ('no', any(s == 6 and ab == 'B' for s, ab in st))
        elif 2 in S_: k = 'eat_open' if any(s == 2 and ab == 'A' for s, ab in st) else 'eat_closed'
        elif 5 in S_: k = 'happy'
        elif S_ & {8, 9, 0xA}: k = 'sick'
        elif S_ & {4, 7}: k = 'surprised'
        elif (1, 'B') in st and (1, 'A') not in st: k = 'blink'
        else: k = 'idle'
        out.append(k)
    return out

def frames(W, c, body, face):
    return [draw(body, k[0], face, mirror=k[1]) if isinstance(k, tuple) else draw(body, k, face) for k in kinds_for(W, c)]

def project(base, games, which='CD'):
    W = _scan_roms(os.path.join(REPO, 'roms'))[base][0]
    g = json.load(open(os.path.join(REPO, games))) if isinstance(games, str) else json.loads(json.dumps(games)); g.pop('placement', None)
    ev = T.CODECS['evolution'].decode(W)
    br = {b['branch']: b for b in ev['branches']}
    br[2]['entries'] = [e for e in br[2]['entries'] if not (e['character'] == 6 and e['min_discipline_mistakes'] == 1)]   # room for STAR's entry
    br[6]['entries'].insert(0, {'min_care_mistakes': 0, 'min_discipline_mistakes': 1, 'next_branch': 15, 'character': 12})   # the secret's branch
    if 'D' in which:
        for e in br[5]['entries']:
            if e['character'] == 10: e['character'] = 13
    names = {'C': 'STAR', 'D': 'PUFF'}
    g['name'] = f'{base}: ' + (g.get('name') if not isinstance(games, str) or 'games' not in games else 'all games') + ' + ' + ' and '.join(names[k] for k in which)
    g['modules'] = [{'use': 'tables', 'params': {'evolution': ev}}] + g['modules'] + [{'use': 'roster', 'params': {'characters': {
        'C': {'name': 'STAR', 'copy_of': 11, 'frames': frames(W, 11, STAR, FACES['star'])},
        'D': {'name': 'PUFF', 'copy_of': 9, 'frames': frames(W, 9, PUFF, FACES['puff'])}}}}]
    g['modules'][-1]['params']['characters'] = {k: v for k, v in g['modules'][-1]['params']['characters'].items() if k in which}
    return g

if __name__ == '__main__':
    os.makedirs(os.path.join(REPO, 'projects', 'roster'), exist_ok=True)
    for base, games in (('P1J', 'projects/P1J_games.json'), ('P2J', 'projects/p2games/P2_games_P2J.json')):
        p = project(base, games); f = os.path.join(REPO, 'projects', 'roster', f'{base}_roster_demo.json')
        json.dump(p, open(f, 'w'), indent=1); print('wrote', os.path.relpath(f, REPO))
    # two eggs, one game (SLOTS): a secret per egg, STAR in egg A and NOVA in egg B (one evolution entry, swapped for egg B)
    p1s = json.load(open(os.path.join(REPO, 'projects', 'P1_AllInOne.json')))
    p1s['modules'] = [m for m in p1s['modules'] if m['use'] not in ('game_menu', 'cards_hilo', 'slots')]
    i = [m['use'] for m in p1s['modules']].index('helpers') + 1
    p1s['modules'][i:i] = [{'use': 'game_menu', 'params': {'games': ['SLOTS']}}, {'use': 'slots'}]
    p1s['name'] = 'two eggs (P1-EN + P1-JPtoEN), one game (SLOTS)'
    p = project('P1-EN', p1s, 'C'); W = _scan_roms(os.path.join(REPO, 'roms'))['P1-EN'][0]
    ro = p['modules'][-1]['params']; ro['characters']['D'] = {'name': 'NOVA', 'copy_of': 11, 'frames': frames(W, 11, NOVA, FACES['star'])}
    ro['per_egg'] = {'B': {'C': 'D'}}; p['name'] += ' (egg A) and NOVA (egg B)'
    f = os.path.join(REPO, 'projects', 'roster', 'P1_two_eggs_SLOTS_STAR_NOVA.json'); json.dump(p, open(f, 'w'), indent=1); print('wrote', os.path.relpath(f, REPO))
    # the perfect baby: no care mistakes and no snacks as a baby -> Marutchi -> Tamatchi (the 3+ discipline one in the
    # stock table, "Tamatchi 1" on the chart) -> Maskutchi (the final one, "Maskutchi 2") -> STAR; the stock table is untouched
    g = json.load(open(os.path.join(REPO, 'projects', 'P1J_games.json'))); W = _scan_roms(os.path.join(REPO, 'roms'))['P1J'][0]
    # all games + the rules hooks + STAR overfill bank 0 as it is: the three room modules make the space (nothing the player sees)
    g['modules'].insert(0, {'use': 'no_lcd_test'}); i = [m['use'] for m in g['modules']].index('bank1_tables') + 1
    g['modules'][i:i] = [{'use': 'overlays_bank1'}, {'use': 'sounds', 'params': {'page': 'bank1'}}]
    g['name'] = 'P1J: all games, and a perfect baby grows into STAR'
    g['modules'] += [{'use': 'secret_path', 'params': {'name': 'perfect baby', 'from': 1, 'conditions': {'care_mistakes_max': 0, 'snacks_max': 0},
                       'path': [{'character': 2, 'branch': 1}, {'character': 3, 'branch': 3}, {'character': 7, 'branch': 15}, {'character': 12, 'branch': 15}]}},
                     {'use': 'rules'},
                     {'use': 'roster', 'params': {'characters': {'C': {'name': 'STAR', 'copy_of': 11, 'frames': frames(W, 11, STAR, FACES['star'])}}}}]
    f = os.path.join(REPO, 'projects', 'roster', 'P1J_perfect_baby_STAR.json'); json.dump(g, open(f, 'w'), indent=1); print('wrote', os.path.relpath(f, REPO))
    # two eggs with all games: room for STAR only (PUFF's 12 more tiles do not fit next to the second egg's graphics)
    P2E = {'format': 'tamakit-project/1', 'name': 'two eggs (P2-A + P2-B)', 'target': 'emulator16', 'inputs': {'base': 'P2-A-JPtoEN', 'egg_b': 'P2-B-JPtoEN'},
           'modules': [{'use': 'overlay_repack'}, {'use': 'p2_two_eggs'}, {'use': 'sleepz_fix'}, {'use': 'helpers'}]}
    p1 = json.load(open(os.path.join(REPO, 'projects', 'P1_AllInOne.json'))); p1['name'] = 'two eggs (P1-EN + P1-JPtoEN), all games'
    for base, games, fn in (('P1-EN', p1, 'P1_two_eggs_STAR'), ('P2-A-JPtoEN', P2E, 'P2_two_eggs_STAR')):
        p = project(base, games, 'C'); f = os.path.join(REPO, 'projects', 'roster', f'{fn}.json')
        json.dump(p, open(f, 'w'), indent=1); print('wrote', os.path.relpath(f, REPO))
