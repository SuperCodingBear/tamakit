#!/usr/bin/env python3
# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Minigame language: the checker refuses broken programs; the optimizer makes the games smaller; the four
reference games compile on every base; and, in the emulator, the ported GUESS, HI-LO and CARDS behave like the
hand-written ones (five rounds, score screen, back to the menu, same time from the game menu), SLOTS spins its reels
at the same speed and pays every forced result as designed (its play time depends on the random result, so it is
not compared). The two P1 test builds pass all checks."""
import json, os, statistics, subprocess, sys
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, REPO); sys.path.insert(0, os.path.join(REPO, 'tools'))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import bases_here as H
from tamakit import minigame as MG
from tamakit.compiler import _scan_roms
res = []
GAMES = ('guess', 'hilo', 'cards', 'slots')
prog = {g: json.load(open(os.path.join(REPO, 'games', g + '.json'))) for g in GAMES}

# 1. the checker
ok = {'name': 't', 'start': [['start_checks'], ['loop', [['present'], ['read_keys'], ['if', ['key', 'B'], [['break']]]]], ['end']]}
bad = {'no end': {'name': 't', 'start': [['start_checks'], ['present']]},
       'no start_checks': {'name': 't', 'start': [['present'], ['end']]},
       'loop that never waits': {'name': 't', 'start': [['start_checks'], ['loop', [['read_keys'], ['if', ['key', 'B'], [['break']]]]], ['end']]},
       'picture of a bad size': {'name': 't', 'pictures': {'p': {'rows': ['###'] * 8}}, 'start': [['start_checks'], ['end']]}}
res.append(('checker: a correct program passes', MG.check(ok) == [], str(MG.check(ok))))
for k, p in bad.items():
    res.append((f'checker: refuses "{k}"', MG.check(p) != [], str(MG.check(p))[:80]))
for k, p in (('unknown statement', ['dance']), ('unknown variable', ['set', 'nope', 1]), ('value too big', ['set', 'happy', 16])):
    try: MG.compile_game({'name': 't', 'start': [['start_checks'], p, ['end']]}, 'P1', None); r = False
    except MG.GameError: r = True
    res.append((f'compiler: refuses {k}', r))

# 2. the optimizer drops only redundant loads: replay both versions abstractly (XP, X known values) and compare
def unopt(p):
    orig = MG.optimize; MG.optimize = lambda L, entries=(): list(L)
    try: return MG.compile_game(p, 'P1', W)[0]
    finally: MG.optimize = orig
W = _scan_roms(os.path.join(REPO, 'roms'))[H.b('P1-EN')][0]
for g in GAMES:
    a = sum(1 for l in unopt(prog[g]) if l[0] != 'label'); b = sum(1 for l in MG.compile_game(prog[g], 'P1', W)[0] if l[0] != 'label')
    res.append((f'optimizer: {g} smaller ({a} -> {b} words)', b < a))
L = MG.compile_game(prog['cards'], 'P1', W)[0]
res.append(('optimizer: no jump to the next line is left', not any(L[i][0] == 'JP' and L[i + 1] == ('label', L[i][1]) for i in range(len(L) - 1))))

# 3. every base compiles all four
found = _scan_roms(os.path.join(REPO, 'roms'))
for bid, (Wb, info) in sorted(found.items()):
    fam = 'P2' if bid.startswith('P2') else 'P1'
    try:
        for g in GAMES: MG.compile_game(prog[g], fam, Wb)
        r = True; d = ''
    except Exception as e: r, d = False, str(e)
    res.append((f'all four games compile for {bid}', r, d))

# 4. emulator: the P1 test builds (all checks), then hand-written vs port
if os.path.exists(os.path.join(REPO, 'projects', 'minigames', 'P1_mg_guess_hilo.json')):   # these test builds use two translation ROMs
  for proj in ('P1_mg_guess_hilo', 'P1_mg_cards_slots'):
      r = subprocess.run([sys.executable, '-m', 'tamakit', 'check', f'projects/minigames/{proj}.json'], cwd=REPO, capture_output=True, text=True)
      res.append((f'{proj}: builds, validator and run checks (games from the menu, forced SLOTS payouts) pass', r.returncode == 0, r.stdout.strip().splitlines()[-2] if r.stdout.strip() else r.stderr[-200:]))
  subprocess.run([sys.executable, 'tools/build_all.py'], cwd=REPO, capture_output=True) if not os.path.exists(os.path.join(REPO, 'build', 'projects', 'TamagotchiP1_AllInOne.bin')) else None
  import compare_games as C
  B = os.path.join(REPO, 'build', 'projects')
  for g in ('guess', 'hilo', 'cards'):
      S = {}
      for port in (False, True):
          f = C.PORT[g] if port else 'TamagotchiP1_AllInOne'
          rep = json.load(open(os.path.join(B, f + '.report.json')))
          S[port] = [C.session(os.path.join(B, f + '.bin'), rep, g, k, port) for k in range(4)]
      back = all(s['back_at'] for s in S[True])
      dh = statistics.mean(s['back_at'] for s in S[False]); dp = statistics.mean(s['back_at'] for s in S[True]) if back else 0
      rounds = all(g == 'slots' or {1, 2, 3, 4, 5} <= set(s['rounds_seen'] or []) for s in S[True])
      res.append((f'{g.upper()}: the port plays to the end and back to the menu like the hand-written one (mean time {dp - 352:.1f} s vs {dh - 352:.1f} s)',
                  back and rounds and abs(dp - dh) < 1.5, f'back {back}, rounds {rounds}'))

  from tamakit import emu
  from tamakit.checks import menu, nib
  per = {}
  for port in (False, True):
      f = C.PORT['slots'] if port else 'TamagotchiP1_AllInOne'
      r = emu.run(os.path.join(B, f + '.bin'), 358, menu(345, 3, ('L', 1), ('L', 1), ('L', 1), ('M', 1)), pclog=0x56)
      ts = [t for t in (float(l.split()[1][2:]) for l in r['pclog']) if 353 < t < 357]
      per[port] = (ts[-1] - ts[0]) / (len(ts) - 1) if len(ts) > 1 else 0
  res.append((f'SLOTS: the reels spin at the hand-written speed ({per[True]:.3f} s vs {per[False]:.3f} s a step)', per[False] and abs(per[True] / per[False] - 1) < 0.08))

  # reported on the device (20 Dec): GUESS showed no arrow and no turn; the SLOTS frame differed from the original
  import collections
  F = emu.run(os.path.join(B, 'P1_mg_guess_hilo.bin'), 358, menu(345, 3, ('M', 1)) + ['354.3:L'], frames=True, shotstep=8192)['ram']
  arrow = max(sum(F[i][y * 32 + x] == '#' for y in range(8, 16) for x in range(8)) for i in range(4 * 354, 4 * 357))
  res.append(('GUESS port: after A, the arrow shows bottom left with the turned pet (as the stock game)', arrow >= 15, f'arrow pixels {arrow}'))
  cols = [0, 1, 2, 11, 20, 29, 30, 31]; pat = []
  for f in ('TamagotchiP1_AllInOne', 'P1_mg_cards_slots'):
      F = emu.run(os.path.join(B, f + '.bin'), 360, menu(345, 3, ('L', 1), ('L', 1), ('L', 1), ('M', 1)), frames=True, shotstep=8192)['ram']
      pat.append(collections.Counter(tuple(''.join(fr[y * 32 + x] for x in cols) for y in range(16)) for fr in F[4 * 355:4 * 359]).most_common(1)[0])
  res.append(('SLOTS port: the frame around the reels is pixel for pixel the original one, in every frame', pat[0][0] == pat[1][0] and pat[1][1] == 16))
  rr = os.path.join(B, 'P1_react_demo.bin'); RS = json.load(open(rr[:-4] + '.report.json'))['symbols']
  pre = menu(345, 3, ('L', 1), ('L', 1), ('L', 1), ('M', 1))
  te = [float(l.split()[1][2:]) for l in emu.run(rr, 400, pre, pclog=int(RS['minigame.react_draw_empty'], 16))['pclog']]
  th = [float(l.split()[1][2:]) for l in emu.run(rr, 400, pre, pclog=int(RS['minigame.react_draw_heart'], 16))['pclog']]
  def won(t, press):
      R = emu.run(rr, int(t) + 3, pre + ([f'{t + 0.45:.2f}:M'] if press else []))['ram']; Rb = emu.run(rr, int(t), pre)['ram']
      return nib(R[-1], 0x81) - nib(Rb[-1], 0x81)
  if te and th:
      res.append(('REACT: pressing on the empty heart loses, leaving it wins; pressing on a full heart wins, missing it loses',
                  (won(te[0], True), won(te[0], False), won(th[0], True), won(th[0], False)) == (0, 1, 1, 0)))
  else: res.append(('REACT: both hearts appear in a 5-round game', False, f'empty {te}, full {th}'))

  for r in res: print(('PASS' if r[1] else 'FAIL'), r[0], ('' if r[1] or len(r) < 3 else '- ' + r[2]))
n = sum(1 for r in res if r[1]); print(f'{n}/{len(res)} minigame checks pass')
sys.exit(0 if n == len(res) else 1)
