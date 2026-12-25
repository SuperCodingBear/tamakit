#!/usr/bin/env python3
# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""The pattern (memory) shape of the game builder, on P1J and P2J from the game menu, in the emulator: the marks are
shown one more each round, each drawn exactly as designed at its place (A left, B middle, C right); a player that
repeats them right (the test reads the sequence from RAM and presses when the game waits) completes every round and
wins a happy heart; left alone, the game ends at the first round with no points; a wrong key ends it there."""
import json, os, sys
from concurrent.futures import ProcessPoolExecutor
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, REPO)
from tamakit.compiler import Compiler
from tamakit import emu, minigame as MG, game_builder as GB, validate, checks
from tamakit.emu import nib
ROMS = os.path.join(REPO, 'roms'); OUT = os.path.join(REPO, 'build', 'tmp'); os.makedirs(OUT, exist_ok=True)
SPEC = {'name': 'simon', 'title': 'SIMON', 'shape': 'pattern', 'rounds': 4, 'win': 3}
V = {n: 0x80 + i for i, n in enumerate(GB.program(SPEC)['vars'])}           # score len i cur k bad ph s0..s3
PICK = ['350:L', '351:L', '352:L', '353:M']                                  # one game in the menu: it opens straight away


def build(base):
    p = json.load(open(os.path.join(REPO, 'projects/games_pack/P1J_jump_dice_quick_stop.json'))); p['inputs']['base'] = base
    p['modules'] = [m for m in p['modules'] if m['use'] not in ('minigame', 'game_menu')]
    p['modules'] += [{'use': 'game_menu', 'params': {'games': ['MG_simon'], 'names': ['SIMON']}}, {'use': 'minigame', 'params': {'program': GB.program(SPEC)}}]
    c = Compiler(p, ROMS, os.path.join(REPO, 'projects/games_pack')).build(); f = os.path.join(OUT, f'pattern_{base}.bin'); open(f, 'wb').write(c.rom_bytes())
    return f, c, [x['message'][:100] for x in validate.static(c) + checks.run_all(c, f) if x['severity'] == 'error']


END = {}
def ram(f, presses, secs):
    return emu.run(f, secs, PICK + presses, pokes=['345:041=0'], shotstep=8192)['ram']           # 4 a second


def at_end(f, presses, secs):
    """RAM just before the game ends (its variables are wiped after), and the happy hearts just after"""
    r = emu.run(f, secs, PICK + presses, pclog=END[f], pokes=['345:041=0'])
    t = [float(l.split('t=')[1].split()[0]) for l in r['pclog']]
    if not t: return None, None
    R = ram(f, presses, secs)
    return R[int(4 * t[0]) - 2], nib(R[min(len(R) - 1, int(4 * t[0]) + 12)], 0x41)


def play(f, wrong_at=None):
    """press the right key each time the game waits (ph = 1), round after round; wrong_at = (round, step): press a wrong key there"""
    presses, last = [], 354.0
    R = ram(f, [], 380)
    seq = [nib(R[4 * 360], V[f's{j}']) for j in range(SPEC['rounds'])]
    for r in range(1, SPEC['rounds'] + 1):
        for j in range(r):
            R = ram(f, presses, int(last) + 40)
            t = next((k for k in range(int(4 * (last + 0.5)), len(R)) if nib(R[k], V['ph']) == 1 and nib(R[k], V['len']) == r and nib(R[k], V['i']) == j and nib(R[k], V['bad']) == 0), None)
            if t is None: return seq, presses, (None, None)
            key = seq[j] if wrong_at != (r, j) else (seq[j] + 1) % 3
            last = t / 4 + 0.3; presses.append(f'{last:.2f}:{"LMR"[key]}')
            if wrong_at == (r, j): break
        if wrong_at and wrong_at[0] == r: break
    return seq, presses, at_end(f, presses, int(last) + 40)


def job(base):
    f, c, e = build(base); END[f] = c.labels['MGEnd']
    seq, pr, R = play(f)
    seq2, pr2, R2 = play(f, wrong_at=(2, 1))
    R0 = at_end(f, [], 420)
    F = emu.run(f, 380, PICK, pokes=['345:041=0'], frames=True, shotstep=8192)['ram']; RR = ram(f, [], 380)
    return e, seq, pr, R, R2, R0, F, RR


if __name__ == '__main__':
    res = []
    check = lambda n, ok, why='': res.append((n, bool(ok), why))
    try: GB.program({'name': 'x', 'shape': 'pattern', 'rounds': 9}); check('rounds past 6 refused', False)
    except GB.BuildError as ex: check('pattern: rounds past 6 refused in words', 'rounds 2-6' in str(ex), str(ex))
    with ProcessPoolExecutor(2) as ex: R = dict(zip(('P1J', 'P2J'), ex.map(job, ('P1J', 'P2J'))))
    want = [[('.' * x + r + '.' * 32)[:32] for r in m] for m, x in zip(GB.MARKS, GB.MARK_X)]
    for base, (e, seq, pr, Rw, Rb, R0, F, RR) in R.items():
        check(f'{base}: a pattern game builds and passes the validator and play checks', not e, e)
        (end, hw) = Rw
        check(f'{base}: repeating the marks right ({len(pr)} presses for the sequence {seq}) completes all 4 rounds and wins a happy heart',
              end and nib(end, V['score']) == 4 and nib(end, V['bad']) == 0 and hw > 0, (pr[:4], end and [nib(end, V[k]) for k in ('score', 'len', 'bad')], hw))
        (endb, hb) = Rb
        check(f'{base}: a wrong key in round 2 ends the game there: 1 round done, no heart', endb and nib(endb, V['score']) == 1 and nib(endb, V['bad']) == 1 and hb == 0, (endb and [nib(endb, V[k]) for k in ('score', 'len', 'bad')], hb))
        (e0, h0) = R0
        check(f'{base}: left alone, the game ends in the first round with no points', e0 and nib(e0, V['score']) == 0 and nib(e0, V['bad']) == 1 and h0 == 0, e0 and [nib(e0, V[k]) for k in ('score', 'len', 'bad')])
        shown = set()
        for k in range(4 * 354, min(len(F), len(RR))):
            if nib(RR[k], V['ph']) == 0 and nib(RR[k], V['len']) >= 1:
                rows = [F[k][y * 32:(y + 1) * 32] for y in range(4, 12)]
                for m in range(3):
                    if rows == want[m]: shown.add(m)
        first = seq[0]
        check(f'{base}: the first mark is shown on its own, exactly as designed at its place ({"ABC"[first]})', first in shown, sorted(shown))
    for n, ok, why in res: print(('PASS ' if ok else 'FAIL ') + n + ('' if ok else f'  - {why}'))
    k = sum(ok for _, ok, _ in res); print(f'{k}/{len(res)} pattern game checks pass'); sys.exit(0 if k == len(res) else 1)
