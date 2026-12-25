#!/usr/bin/env python3
# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Play each game many times, the hand-written one (P1 all-in-one) and its minigame-language port, and compare:
rounds played, wins, the happy hearts afterwards, time to the end, return to the game menu. Sessions differ by when
the buttons are pressed (B every `gap` seconds from `t0`; A first on some, so CARDS / HI-LO get both answers).
usage: python3 tools/compare_games.py [sessions]   (needs the ROMs built: tools/build_all.py and the two test projects)"""
import json, os, sys, statistics
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, REPO)
from tamakit import emu
from tamakit.checks import menu, nib
B = os.path.join(REPO, 'build', 'projects')
HAND = os.path.join(B, 'TamagotchiP1_AllInOne')
PORT = {'guess': 'P1_mg_guess_hilo', 'hilo': 'P1_mg_guess_hilo', 'cards': 'P1_mg_cards_slots', 'slots': 'P1_mg_cards_slots'}
IDX = {'guess': 0, 'hilo': 1, 'cards': 2, 'slots': 3}


def sym(rep, *names):
    for n in names:
        if n in rep['symbols']: return int(rep['symbols'][n], 16)


def session(rom, rep, game, k, port):
    gap = (1.6, 1.9, 2.2, 2.5)[k % 4]; t0 = 352 + 0.37 * k
    keys = ['A' if (k // 4) % 2 and i % 2 == 0 and game in ('cards', 'hilo') else 'M' for i in range(18)]
    presses = menu(345, 3, *([('L', 1)] * IDX[game]), ('M', 1)) + [f'{t0 + gap * i:.2f}:{c}' for i, c in enumerate(keys)]
    gm = sym(rep, 'game_menu.GMenu', 'GMenu')
    r = emu.run(rom, 440, presses, pclog=gm)
    back = [float(l.split()[1][2:]) for l in r['pclog'] if float(l.split()[1][2:]) > 350]
    R = r['ram']; h0 = nib(R[348], 0x41); h1 = nib(R[-1], 0x41)
    if port:
        prog = json.load(open(os.path.join(REPO, 'games', game + '.json')))
        va = lambda v: 0x80 + prog['vars'].index(v) if v in prog['vars'] else None
        rounds_a, wins_a = va('rounds'), va('wins')
    else:
        rounds_a, wins_a = {'hilo': (0x82, 0x83), 'cards': (0x82, 0x83), 'guess': (0x82, 0x83), 'slots': (None, None)}[game]
    t_end = back[0] if back else None
    seen = sorted({nib(R[t], rounds_a) for t in range(350, int(t_end or 439))}) if rounds_a else None
    wins = nib(R[int(t_end) - 1], wins_a) if wins_a and t_end else None
    return dict(back_at=t_end, happy=(h0, h1), rounds_seen=seen, wins=wins)


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 8
    out = {}
    for game in ('hilo', 'cards', 'guess', 'slots'):
        for port in (False, True):
            rom = os.path.join(B, (PORT[game] if port else 'TamagotchiP1_AllInOne') + '.bin')
            rep = json.load(open(os.path.join(B, (PORT[game] if port else 'TamagotchiP1_AllInOne') + '.report.json')))
            S = [session(rom, rep, game, k, port) for k in range(n)]
            out[f'{game} {"port" if port else "hand"}'] = S
            ok = [s for s in S if s['back_at']]
            dur = [s['back_at'] - 352 for s in ok]
            print(f'{game:6s} {"port" if port else "hand"}: back at menu {len(ok)}/{n}, '
                  f'time {statistics.mean(dur):.1f} s (min {min(dur):.1f}, max {max(dur):.1f}), '
                  f'wins {[s["wins"] for s in S]}, happy {[f"{a}>{b}" for a, b in (s["happy"] for s in S)]}, '
                  f'all 5 rounds {sum(1 for s in S if s["rounds_seen"] and {1,2,3,4,5} <= set(s["rounds_seen"]))}/{n}' if dur else f'{game} {port}: never back at the menu')
    json.dump(out, open(os.path.join(B, 'compare_games.json'), 'w'), indent=1)


if __name__ == '__main__':
    main()
