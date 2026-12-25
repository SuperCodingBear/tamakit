#!/usr/bin/env python3
# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Calendar (modules/calendar.py) and main-screen backgrounds (modules/scenes.py), in the emulator on P1J: the start
date at power-on, midnight moves the day on (and the special day's flag), the end of a month and of the year, the
set-the-date screen from the game menu, a secret on a special day (and not the day before), and backgrounds by the
clock (day / night) and by a special day, drawn behind the pet."""
import json, os, re, sys
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, REPO)
from tamakit.compiler import Compiler
from tamakit import emu, validate, checks
from tamakit.emu import nib
ROMS = os.path.join(REPO, 'roms'); OUT = os.path.join(REPO, 'build', 'tmp'); os.makedirs(OUT, exist_ok=True)
res = []
def check(n, ok, why=''): res.append((n, bool(ok), why))
def build(extra, games=('MG_jump',), name='c'):
    p = json.load(open(os.path.join(REPO, 'projects/games_pack/P1J_jump_dice_quick_stop.json')))
    p['modules'] = [m for m in p['modules'] if m['use'] not in ('minigame', 'game_menu')]
    p['modules'] += [{'use': 'game_menu', 'params': {'games': list(games), 'names': [g[3:].upper() for g in games]}},
                     {'use': 'minigame', 'params': {'program': '../../games/pack/jump.json'}}] + extra + [{'use': 'rules', 'params': {'vars': {}, 'rules': []}}]
    c = Compiler(p, ROMS, os.path.join(REPO, 'projects/games_pack')).build(); f = os.path.join(OUT, f'cal_{name}.bin'); open(f, 'wb').write(c.rom_bytes())
    e = [x['message'][:90] for x in validate.static(c) + checks.run_all(c, f) if x['severity'] == 'error']
    note = next((n for n in c.report()['notes'] if 'calendar: month' in n), '')
    return f, e, [int(x, 16) for x in re.findall(r'0x([0-9A-F]{3})', note)]
clock = lambda t, hh, mm=0: [f'{t}:015={hh >> 4:X}', f'{t}:014={hh & 15:X}', f'{t}:013={mm // 10:X}', f'{t}:012={mm % 10:X}']
EVO = lambda t: [f'{t}:210=0', f'{t}:211=0', f'{t}:212=0']
XMAS = [{'name': 'christmas', 'month': 12, 'day': 25}]
f, e, (M, DT, DO, EV) = build([{'use': 'calendar', 'params': {'start': [12, 24], 'events': XMAS}}], ('MG_date', 'MG_jump'), 'a')
check('calendar with the set screen and JUMP: builds, passes the validator and play checks', not e, e)
date = lambda R, t: (nib(R[t], M), nib(R[t], DT) * 10 + nib(R[t], DO), nib(R[t], EV))
R = emu.run(f, 520, [], pokes=clock(400, 23, 59))['ram']
check('power-on: the start date (24 Dec), no special day', date(R, 380) == (12, 24, 0), date(R, 380))
check('midnight: 25 Dec, and the Christmas flag is up', date(R, 515) == (12, 25, 1), date(R, 515))
pr = ['350:L', '351:L', '352:L', '353:M', '357.5:M', '361:M', '363:M', '366:L', '369:R']
R = emu.run(f, 375, pr)['ram']
check('set screen from the game menu: B B = two days on, A = next month (day 1), C leaves', (date(R, 365), date(R, 368)) == ((12, 26, 0), (1, 1, 0)), (date(R, 365), date(R, 368)))
for start, want in (([12, 31], (1, 1)), ([2, 29], (3, 1)), ([4, 30], (5, 1))):
    f2, _, (M2, DT2, DO2, _e) = build([{'use': 'calendar', 'params': {'start': start, 'events': [], 'set_screen': False}}], name=f'm{start[0]}')
    R = emu.run(f2, 520, [], pokes=clock(400, 23, 59))['ram']
    got = (nib(R[515], M2), nib(R[515], DT2) * 10 + nib(R[515], DO2))
    check(f'{start[1]}/{start[0]} at midnight -> {want[1]}/{want[0]}', got == want, got)
sec = {'use': 'secrets', 'params': {'secrets': [{'character': 11, 'from': [2], 'conditions': [{'type': 'special_day', 'name': 'christmas'}]}]}}
for day, want in ((25, True), (24, False)):
    f3, e3, _ = build([{'use': 'calendar', 'params': {'start': [12, day], 'events': XMAS, 'set_screen': False}}, sec], name=f's{day}')
    ch = nib(emu.run(f3, 470, [], pokes=EVO(350) + EVO(430))['ram'][465], 0x5D)
    check(f'a Christmas secret: a child evolving on {day} Dec ' + ('becomes it' if want else 'does not'), (ch == 11) == want and not e3, (ch, e3))
waves = ['..##....' * 4, '##..##..' * 4]; stars = ['#.......' * 4, '....#...' * 4]; tree = ['...#....', '..###...', '.#####..', '...#....']
scn = {'use': 'scenes', 'params': {'scenes': [{'name': 'day', 'frames': 1, 'layers': [{'rows': waves}]}, {'name': 'night', 'frames': 1, 'layers': [{'rows': stars}]},
                                              {'name': 'xmas', 'frames': 1, 'layers': [{'rows': tree, 'x': 24, 'y': 0}]}],
                                   'backgrounds': [{'scene': 'xmas', 'special_day': 'christmas'}, {'scene': 'night', 'hours': [20, 6]}, {'scene': 'day', 'hours': [6, 20]}]}}
f4, e4, _ = build([{'use': 'calendar', 'params': {'start': [12, 24], 'events': XMAS, 'set_screen': False}}, scn], name='bg')
check('backgrounds with the calendar: builds and passes the play checks', not e4, e4)
F = emu.run(f4, 420, [], frames=True, shotstep=32768)['ram']
top = lambda F, t: [F[t][:512][i * 32:(i + 1) * 32] for i in range(4)]
pet = lambda F, t: any('#' in F[t][:512][i * 32:(i + 1) * 32] for i in range(8, 16))
check('by day (the boot clock): the day background behind the pet', top(F, 360)[:2] == waves and pet(F, 360), top(F, 360))
F = emu.run(f4, 420, [], pokes=clock(380, 21), frames=True, shotstep=32768)['ram']
check('at 21:00: the night background', top(F, 400)[:2] == stars, top(F, 400))
F = emu.run(f4, 520, [], pokes=clock(400, 23, 59), frames=True, shotstep=32768)['ram']
check('on Christmas (after midnight): the Christmas background wins over the time of day', [r[24:32] for r in top(F, 515)] == tree, top(F, 515))
for n, ok, why in res: print(('PASS ' if ok else 'FAIL ') + n + ('' if ok else f'  - {why}'))
k = sum(ok for _, ok, _ in res); print(f'{k}/{len(res)} calendar and background checks pass'); sys.exit(0 if k == len(res) else 1)
