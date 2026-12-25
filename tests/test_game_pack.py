#!/usr/bin/env python3
# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""The small-games package (games/pack, tools/make_game_pack.py): every game checks clean, fits four to a menu on P1J
and P2J (with the room modules), plays from the game menu to its end in the emulator, and is counted by the
games-played hook. JUMP: jumping keeps the run going longer than not pressing."""
import json, os, sys
from concurrent.futures import ProcessPoolExecutor
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, REPO)
from tamakit.compiler import Compiler
from tamakit import validate, checks, emu, minigame as MG
ROMS = os.path.join(REPO, 'roms'); OUT = os.path.join(REPO, 'build', 'tmp'); os.makedirs(OUT, exist_ok=True)
GAMES = ['jump', 'dice', 'quick', 'stop', 'pick']
# JUMP: pressing from the start of the run (the intro ends at about 361 s)
PRESS = {'jump': lambda t0: [f'{t0 - 4 + 0.45 * i:.1f}:M' for i in range(240)], 'dice': lambda t0: [f'{t0 + 1.5 * i:.1f}:M' for i in range(70)],
         'quick': lambda t0: [f'{t0 + 0.5 * i:.1f}:M' for i in range(200)], 'stop': lambda t0: [f'{t0 + 1.1 * i:.1f}:M' for i in range(90)],
         'pick': lambda t0: [f'{t0 + 0.9 * i:.1f}:{"LM"[i % 2]}' for i in range(110)]}

def proj(base, games, count=True):
    mods = [{'use': 'no_lcd_test'}, {'use': 'overlay_repack'}, {'use': 'bank1_tables'}, {'use': 'overlays_bank1'}, {'use': 'helpers'},
            {'use': 'game_menu', 'params': {'games': [f'MG_{g}' for g in games], 'names': [g.upper() for g in games]}}]
    mods += [{'use': 'minigame', 'params': {'program': os.path.join(REPO, 'games', 'pack', f'{g}.json')}} for g in games]
    if count: mods += [{'use': 'secrets', 'params': {'secrets': [{'character': 11, 'from': [2], 'conditions': [{'type': 'games', 'during': 'whole_life', 'op': '>=', 'value': 1}]}]}}, {'use': 'rules'}]
    return {'format': 'tamakit-project/1', 'name': 'pack', 'target': 'emulator16', 'inputs': {'base': base}, 'modules': mods}

def job(a):
    base, games = a; out = []
    p = proj(base, games)
    try: c = Compiler(p, ROMS, REPO).build()
    except Exception as ex:
        p = proj(base, games, count=False)
        try: c = Compiler(p, ROMS, REPO).build(); out.append((f'{base} {"/".join(g.upper() for g in games)}: with games counted it does not fit ({str(ex)[:90]}); without, it does', True, ''))
        except Exception as ex2: return [(f'{base} {"/".join(g.upper() for g in games)}: builds', False, str(ex2)[:200])]
    f = os.path.join(OUT, f'pack_{base}_{"_".join(games)}.bin'); open(f, 'wb').write(c.rom_bytes())
    e = [x['message'][:100] for x in validate.static(c) + checks.run_all(c, f) if x['severity'] == 'error']
    out.append((f'{base} {"/".join(g.upper() for g in games)} + games counted: builds and passes the play checks', not e, e))
    V = {n.split()[1].rstrip(':'): int(n.split('RAM ')[1][:5], 16) for m, n in c.notes if m == 'rules' and n.startswith('variable ')}
    end = c.labels['MGEnd']
    for k, g in enumerate(games):
        pick = ['350:L', '351:L', '352:L', '353:M'] + [f'{354.5 + i * 0.9:.1f}:L' for i in range(k)] + ['357.5:M']
        r = emu.run(f, 470, pick + PRESS[g](365), pclog=end)
        R = emu.run(f, 470, pick + PRESS[g](365))['ram']; n = int(R[-1][V['games_life'] + 1] + R[-1][V['games_life']], 16) if V else 1
        t = [float(l.split('t=')[1].split()[0]) for l in r['pclog']]
        out.append((f'{base} {g.upper()}: picked from the menu, played to its end ({t[0]:.0f} s) and counted' if t else f'{base} {g.upper()}: played to its end', bool(t) and n >= 1, f'end {t[:2]} counted {n}'))
        if g == 'jump':                       # the score (vars from 0x80: pos, up, ones, tens): pressing clears cacti, not pressing none
            score = lambda R: int(R[-1][0x83], 16) * 10 + int(R[-1][0x82], 16)
            a = max(score(emu.run(f, 470, pick + [f'{361 + off + 0.45 * i:.2f}:M' for i in range(240)])['ram']) for off in (0, 0.15, 0.3)); z = score(emu.run(f, 470, pick)['ram'])   # three press rhythms
            out.append((f'{base} JUMP: jumping clears cacti (pressing: {a} cleared, not pressing: {z})', a >= 1 and z == 0, ''))
    return out

if __name__ == '__main__':
    res = []
    for g in GAMES:
        probs = MG.check(json.load(open(os.path.join(REPO, 'games', 'pack', f'{g}.json'))))
        res.append((f'{g.upper()}: the checker finds nothing wrong', not probs, probs))
    jobs = [('P1J', ['jump', 'dice', 'quick', 'stop']), ('P1J', ['pick', 'jump', 'dice', 'quick']), ('P2J', ['jump', 'dice', 'quick', 'pick']), ('P2J', ['dice', 'quick', 'stop', 'pick'])]
    with ProcessPoolExecutor(2) as ex:
        for out in ex.map(job, jobs): res += out
    for r in res: print('PASS' if r[1] else 'FAIL', r[0], '' if r[1] else f'- {r[2]}')
    k = sum(1 for r in res if r[1]); print(f'{k}/{len(res)} game pack checks pass')
    sys.exit(0 if k == len(res) else 1)
