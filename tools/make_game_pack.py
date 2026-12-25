#!/usr/bin/env python3
# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""The small-games package (user, 21 Dec): JUMP, DICE, QUICK, STOP, PICK, written in the minigame language
(docs/MINIGAMES.md) and saved as games/pack/*.json. Pictures that move are strips chosen by a variable (the language
places pictures at fixed columns). Every game starts with start_checks, keeps C as quit, ends with "end" (so it is
counted by the games-played hook like every other game), and gives the stock reward: +1 happy heart for a win."""
import json, os
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(REPO, 'games', 'pack'); os.makedirs(OUT, exist_ok=True)


def blank(w=32): return [['.'] * w for _ in range(8)]
def put(g, pic, x, y0=0):
    for y, row in enumerate(pic):
        for i, ch in enumerate(row):
            if ch == '#' and 0 <= x + i < len(g[0]) and 0 <= y0 + y < 8: g[y0 + y][x + i] = '#'
    return g
def rows(g): return [''.join(r) for r in g]

CACTUS = ['.#.', '##.', '.##', '.#.']                    # 3 x 4, stands on the ground line
RUN1 = ['..##....', '..##....', '.####...', '#.##.#..', '..##....', '.#..#...', '#....#..', '########']
RUN2 = ['..##....', '..##....', '.####...', '#.##.#..', '..##....', '..##....', '..#.#...', '########']
JUMPR = ['..##....', '..##....', '#####...', '..##.#..', '..##....', '.#..#...', '.#..#...', '........']
HEART = ['.##.##..', '########', '########', '.######.', '..####..', '...##...', '........', '........']
BANG = ['...##...', '...##...', '...##...', '...##...', '...##...', '........', '...##...', '........']
CUP = ['........', '.######.', '.#....#.', '.#....#.', '..#..#..', '..####..', '........', '........']
ARROW = ['...#....', '..###...', '.#####..', '...#....', '...#....', '........', '........', '........']
MARK = ['.##.', '####', '####', '.##.', '....', '....', '....', '....']


TALL = ['.#..', '##.#', '.###', '.#..', '.#..']        # 4 x 5, the second cactus


def jump():
    xs = [28, 24, 20, 16, 12, 8, 4, 0]                     # cactus places, one step each, from the right edge; 8 = none
    pics = {}
    for k, shape in enumerate((CACTUS,)):
        for i, x in enumerate(xs):
            g = blank(); g[7] = ['#'] * 32                 # the ground
            put(g, shape, x + 1, 7 - len(shape))
            pics[f'g{k}{i}'] = {'rows': rows(g)}
    g = blank(); g[7] = ['#'] * 32; pics['g8'] = {'rows': rows(g)}
    pics.update(r1={'rows': RUN1}, r2={'rows': RUN2}, up={'rows': JUMPR})
    step = lambda lvl, w: ['if', ['==', 'lvl', lvl], [['wait', w]]]
    hit = ['or', ['==', 'pos', 5], ['==', 'pos', 6]]           # a cactus under the jumper's columns (4-11)
    return {'name': 'jump', 'title': 'JUMP', 'about': 'Press B to jump over the cacti: they come from the right edge at random gaps. Every 10 cleared they come faster; clear 30 to win (+1 happy heart). Hit one and the run ends.',
            'vars': ['pos', 'up', 'ones', 'tens', 'lvl', 'gap', 'leg', 'won'],
            'pictures': pics,
            'start': [['start_checks'], ['pet', 'state', 5], ['intro', [['picture', 'g8', 0, 'bottom'], ['picture', 'r1', 4, 'bottom']]],
                      ['set', 'pos', 8], ['set', 'gap', 3], ['set', 'up', 0], ['set', 'ones', 0], ['set', 'tens', 0], ['set', 'lvl', 0], ['set', 'won', 0], ['set', 'leg', 0],
                      ['loop', [
                          ['read_keys'], ['if', ['key', 'C'], [['quit']]],
                          ['if', ['and', ['key', 'B'], ['==', 'up', 0]], [['set', 'up', 4], ['beep']]],
                          ['clear'],
                          ['if', ['==', 'pos', 8], [['picture', 'g8', 0, 'bottom']],
                           [['picture_n', [f'g0{i}' for i in range(8)], 'pos', 0, 'bottom']]],
                          ['if', ['>', 'up', 0], [['picture', 'up', 4, 'top']], [['picture_n', ['r1', 'r2'], 'leg', 4, 'bottom']]],
                          ['present'],
                          ['if', ['and', ['==', 'up', 0], hit], [['react', 'lose'], ['break']]],
                          step(0, 3), step(1, 1),
                          ['add', 'leg', 1], ['if', ['==', 'leg', 2], [['set', 'leg', 0]]],
                          ['if', ['>', 'up', 0], [['sub', 'up', 1]]],
                          ['if', ['==', 'pos', 8],
                           [['if', ['==', 'gap', 0], [['set', 'pos', 0], ['set', 'gap', ['random', 6]]], [['sub', 'gap', 1]]]],
                           [['add', 'pos', 1],
                            ['if', ['==', 'pos', 8], [['add', 'ones', 1],
                                                     ['if', ['==', 'ones', 10], [['set', 'ones', 0], ['add', 'tens', 1], ['add', 'lvl', 1]]],
                                                     ['if', ['==', 'tens', 3], [['set', 'won', 1], ['break']]]]]]]]],
                      ['clear'], ['digit', 'tens', 8, 'top'], ['digit', 'ones', 16, 'top'], ['present'], ['wait', 64],
                      ['if', ['==', 'won', 1], [['reward', 'happy'], ['react', 'win']]],
                      ['weight_down'], ['end']]}


def dice():
    return {'name': 'dice', 'title': 'DICE', 'about': 'Your die spins: press B to stop it. Then the pet rolls. Higher wins the round; 5 rounds, 3 wins = +1 happy heart. Watch the spin and you can stop on a high number.',
            'vars': ['rounds', 'wins', 'me', 'pet', 'r'],
            'pictures': {},
            'start': [['start_checks'], ['pet', 'state', 5], ['pet', 'draw'], ['intro'], ['set', 'rounds', 5], ['set', 'wins', 0],
                      ['while', ['>', 'rounds', 0], [
                          ['set', 'me', 1], ['read_keys'],
                          ['loop', [['pet', 'draw'], ['digit', 'me', 24, 'top'], ['present'], ['read_keys'],
                                    ['if', ['key', 'C'], [['quit']]], ['if', ['key', 'B'], [['beep'], ['break']]],
                                    ['add', 'me', 1], ['if', ['==', 'me', 7], [['set', 'me', 1]]]]],
                          ['repeat', 5, [['set', 'r', ['random', 6]], ['add', 'r', 1], ['pet', 'draw'], ['digit', 'me', 24, 'top'], ['digit', 'r', 24, 'bottom'], ['present']]],
                          ['set', 'pet', ['random', 6]], ['add', 'pet', 1],
                          ['pet', 'draw'], ['digit', 'me', 24, 'top'], ['digit', 'pet', 24, 'bottom'], ['present'], ['wait', 32],
                          ['if', ['>', 'me', 'pet'], [['add', 'wins', 1], ['react', 'win']], [['if', ['<', 'me', 'pet'], [['react', 'lose']]]]],
                          ['sub', 'rounds', 1]]],
                      ['score', 'wins', 5], ['if', ['>=', 'wins', 3], [['reward', 'happy'], ['react', 'win']], [['react', 'lose']]], ['weight_down'], ['end']]}


def quick():
    return {'name': 'quick', 'title': 'QUICK', 'about': 'A quick draw against the pet: when "!" appears, press B before the pet does. Pressing before the "!" is a foul. 5 rounds, 3 wins = +1 happy heart.',
            'vars': ['rounds', 'wins', 'd', 'foul', 'mine', 'petd'],
            'pictures': {'bang': {'rows': BANG}},
            'start': [['start_checks'], ['pet', 'state', 5], ['pet', 'draw'], ['intro'], ['set', 'rounds', 5], ['set', 'wins', 0],
                      ['while', ['>', 'rounds', 0], [
                          ['set', 'foul', 0], ['set', 'mine', 0], ['read_keys'],
                          ['set', 'd', ['random', 8]], ['add', 'd', 3],
                          ['repeat', 'd', [['pet', 'draw'], ['present'], ['read_keys'], ['if', ['key', 'C'], [['quit']]], ['if', ['key', 'B'], [['set', 'foul', 1], ['break']]]]],
                          ['if', ['==', 'foul', 0], [
                              ['set', 'petd', ['random', 3]], ['add', 'petd', 1],
                              ['repeat', 'petd', [['pet', 'draw'], ['picture', 'bang', 24, 'top'], ['present'], ['read_keys'], ['if', ['key', 'B'], [['set', 'mine', 1], ['break']]]]]]],
                          ['beep'],
                          ['if', ['==', 'mine', 1], [['add', 'wins', 1], ['react', 'win']], [['react', 'lose']]],
                          ['sub', 'rounds', 1]]],
                      ['score', 'wins', 5], ['if', ['>=', 'wins', 3], [['reward', 'happy'], ['react', 'win']], [['react', 'lose']]], ['weight_down'], ['end']]}


def stop():
    pics = {}
    for i in range(8):                                     # the marker at each of 8 places under a track with the target box
        g = blank(); g[0] = ['#'] * 32
        for x in (12, 19): g[1][x] = g[2][x] = '#'
        put(g, MARK, 4 * i, 3)
        pics[f's{i}'] = {'rows': rows(g)}
    step = lambda r, w: ['if', ['==', 'rounds', r], [['wait', w]]]
    return {'name': 'stop', 'title': 'STOP', 'about': 'The marker runs back and forth: press B to stop it inside the box. It gets faster every round. 5 rounds, 3 wins = +1 happy heart.',
            'vars': ['rounds', 'wins', 'pos', 'dir', 'hit'],
            'pictures': pics,
            'start': [['start_checks'], ['pet', 'state', 5], ['pet', 'draw'], ['intro'], ['set', 'rounds', 5], ['set', 'wins', 0],
                      ['while', ['>', 'rounds', 0], [
                          ['set', 'pos', 0], ['set', 'dir', 0], ['set', 'hit', 0], ['read_keys'],
                          ['loop', [['pet', 'draw'], ['picture_n', [f's{i}' for i in range(8)], 'pos', 0, 'bottom'], ['present'], ['read_keys'],
                                    ['if', ['key', 'C'], [['quit']]], ['if', ['key', 'B'], [['beep'], ['break']]],
                                    step(5, 4), step(4, 3), step(3, 2), step(2, 1),
                                    ['if', ['==', 'dir', 0], [['add', 'pos', 1], ['if', ['==', 'pos', 7], [['set', 'dir', 1]]]],
                                     [['sub', 'pos', 1], ['if', ['==', 'pos', 0], [['set', 'dir', 0]]]]]]],
                          ['wait', 16],
                          ['if', ['or', ['==', 'pos', 3], ['==', 'pos', 4]], [['add', 'wins', 1], ['react', 'win']], [['react', 'lose']]],
                          ['sub', 'rounds', 1]]],
                      ['score', 'wins', 5], ['if', ['>=', 'wins', 3], [['reward', 'happy'], ['react', 'win']], [['react', 'lose']]], ['weight_down'], ['end']]}


def pick():
    cups = blank(); [put(cups, CUP, x) for x in (2, 12, 22)]
    pics = {'cups': {'rows': rows(cups)}}
    for i, x in enumerate((2, 12, 22)):
        pics[f'a{i}'] = {'rows': rows(put(blank(), ARROW, x))}
        pics[f'h{i}'] = {'rows': rows(put(blank(), HEART, x))}
    return {'name': 'pick', 'title': 'PICK', 'about': 'The pet hides a heart under one of three cups. A moves the arrow, B picks. 5 rounds, 2 finds = +1 happy heart.',
            'vars': ['rounds', 'wins', 'at', 'here', 'done'],
            'pictures': pics,
            'start': [['start_checks'], ['pet', 'state', 5], ['pet', 'draw'], ['intro'], ['set', 'rounds', 5], ['set', 'wins', 0],
                      ['while', ['>', 'rounds', 0], [
                          ['set', 'here', ['random', 3]], ['set', 'at', 1], ['read_keys'], ['idle_reset'],
                          ['loop', [['clear'], ['picture', 'cups', 0, 'top'], ['picture_n', ['a0', 'a1', 'a2'], 'at', 0, 'bottom'], ['present'], ['read_keys'],
                                    ['if', ['key', 'C'], [['quit']]], ['if', ['idle_over'], [['exit']]],
                                    ['if', ['key', 'A'], [['beep'], ['add', 'at', 1], ['if', ['==', 'at', 3], [['set', 'at', 0]]]]],
                                    ['if', ['key', 'B'], [['beep'], ['break']]]]],
                          ['clear'], ['picture_n', ['h0', 'h1', 'h2'], 'here', 0, 'top'], ['picture_n', ['a0', 'a1', 'a2'], 'at', 0, 'bottom'], ['present'], ['wait', 40],
                          ['if', ['==', 'at', 'here'], [['add', 'wins', 1], ['react', 'win']], [['react', 'lose']]],
                          ['sub', 'rounds', 1]]],
                      ['score', 'wins', 5], ['if', ['>=', 'wins', 2], [['reward', 'happy'], ['react', 'win']], [['react', 'lose']]], ['weight_down'], ['end']]}


if __name__ == '__main__':
    for g in (jump(), dice(), quick(), stop(), pick()):
        f = os.path.join(OUT, g['name'] + '.json'); json.dump(g, open(f, 'w'), indent=1); print('wrote', os.path.relpath(f, REPO))
