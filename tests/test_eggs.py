#!/usr/bin/env python3
# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Eggs to choose from (modules/eggs.py), in the emulator on P1J and P2J: the egg screen at power-on shows the egg's
number, A goes to the next egg and wraps, B picks it; each egg hatches its own baby; after a death the A+C restart
shows the egg screen again without the A of A+C moving to the next egg; a secret whose condition is an egg (B, C)
happens only for that egg, and Watch it happen (secret_run with eggs) picks the egg by itself, also for a secret
that grows out of an egg's own baby."""
import os, sys
from concurrent.futures import ProcessPoolExecutor
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, REPO)
from tamakit.compiler import Compiler
from tamakit import emu, validate, checks, secret_run as SR, tables as T, bases
from tamakit.emu import nib
ROMS = os.path.join(REPO, 'roms'); OUT = os.path.join(REPO, 'build', 'tmp'); os.makedirs(OUT, exist_ok=True)
FILES = {'P1J': 'P1J.orig.bin', 'P2J': 'P2J.orig.bin'}
EGGS = [{'baby': 1}, {'baby': 1}, {'baby': 2}]      # A and B: the stock baby (their trees differ by secrets); C: character 2
pre = lambda k: ''.join(f'{0.5 + 0.4 * i:.1f}:L,' for i in range(k))


def build(base, secrets=None, tag=''):
    mods = [{'use': 'bank1_tables'}, {'use': 'eggs', 'params': {'eggs': EGGS}}]
    if secrets: mods += [{'use': 'secrets', 'params': secrets}, {'use': 'rules'}]
    p = {'format': 'tamakit-project/1', 'name': 'eggs', 'target': 'emulator16', 'inputs': {'base': base}, 'modules': mods}
    c = Compiler(p, ROMS, REPO).build(); f = os.path.join(OUT, f'eggs_{base}{tag}.bin'); open(f, 'wb').write(c.rom_bytes())
    errs = [x['message'][:100] for x in validate.static(c) + checks.run_all(c, f) if x['severity'] == 'error']
    return f, c, errs


def screens(base):
    f, _, _ = build(base)
    out = []
    for k in range(3):                  # no A, one A, two As: the screen at 2.5 s (the screen follows a key in about a second)
        F = emu.run(f, 3, prefix=pre(k), frames=True, shotstep=16384)['ram']
        out.append(tuple(F[5][r * 32 + 24:r * 32 + 32] for r in range(1, 7)))
    r = emu.run(f, 5, prefix='0.3:L,1.0:L,1.7:L,')['ram']
    return out, [nib(x, 0x0A) for x in r[:3]]


def hatch(args):
    base, k = args
    f, _, _ = build(base)
    r = emu.run(f, 420, pokes=['340:210=0', '340:211=0', '340:212=0'], prefix=pre(k))['ram']      # then evolve it
    return nib(r[330], 0x5D), nib(r[330], 0x5E), nib(r[200], 0x0A), nib(r[330], 0x050), nib(r[419], 0x5D)


def restart(base):
    f, _, _ = build(base)
    r = emu.run(f, 900, ['530:LR:1.5', '534:L', '535:L', '536.5:M'] + [f'{540 + 0.6 * i:.1f}:L' for i in range(10)] + ['550:R'], pokes=['345:05C=6'])['ram']
    return nib(r[533], 0x0A), nib(r[537], 0x0A), nib(r[899], 0x5D)


def secret(args):
    base, cond_egg, frm, egg_pressed = args
    W = bases.words(open(os.path.join(ROMS, FILES[base]), 'rb').read()); evo = T.CODECS['evolution'].decode(W)
    conds = [{'type': 'egg', 'value': cond_egg}] if cond_egg else []
    design = {'secrets': [{'name': 's', 'character': 11, 'from': [frm], 'conditions': conds}]}
    f, c, errs = build(base, design, f'_s{cond_egg}{frm}')
    P = SR.plan(design, 0, c.report()['notes'], evo, eggs=[e['baby'] for e in EGGS])
    end = nib(emu.run(f, P['secs'], P['presses'], pokes=P['pokes'], prefix=P['prefix'])['ram'][P['secs'] - 1], 0x5D)
    other = None
    if egg_pressed is not None:          # the control: the same run on another egg
        other = nib(emu.run(f, P['secs'], P['presses'], pokes=P['pokes'], prefix=pre(egg_pressed))['ram'][P['secs'] - 1], 0x5D)
    return errs, P['prefix'], P['steps'][0], end, other


if __name__ == '__main__':
    res = []
    check = lambda n, ok, why='': res.append((n, bool(ok), why))
    for base in ('P1J', 'P2J'):
        _, _, e = build(base); check(f'{base}: three eggs build and pass the validator and play checks', not e, e)
    with ProcessPoolExecutor(2) as ex:
        H = dict(zip([(b, k) for b in ('P1J', 'P2J') for k in range(3)], ex.map(hatch, [(b, k) for b in ('P1J', 'P2J') for k in range(3)])))
        S = ex.map(screens, ['P1J']); R = ex.map(restart, ['P1J', 'P2J'])
        SEC = list(ex.map(secret, [('P1J', 'B', 1, 0), ('P1J', 'C', 2, 1), ('P1J', None, 2, None), ('P2J', 'B', 1, 0)]))
    s = list(S)[0]
    check('P1J egg screen: a different number for egg A, B and C; three As wrap back to egg A', len(set(s[0])) == 3 and s[1] == [0, 2, 0], s)
    for base in ('P1J', 'P2J'):
        got = [H[(base, k)] for k in range(3)]
        check(f'{base}: egg A and egg B hatch character 1, egg C character 2 (state 1)',
              [g[:2] for g in got] == [(1, 1), (1, 1), (2, 1)] and [g[2] for g in got] == [0, 2, 4], got)
        check(f'{base}: egg C\'s baby (character 2) starts on the branch character 2 has in the table (1) and grows into a teen (3 or 4) as character 2 does; the stock baby into character 2',
              got[2][3] == 1 and got[2][4] in (3, 4) and got[0][3] == 0 and got[0][4] == 2, got)
    for base, r in zip(('P1J', 'P2J'), R):
        check(f'{base}: after a death the A+C restart shows the egg screen on egg A (the A of A+C is not taken), A A picks egg C, which hatches character 2', r == (0, 4, 2), r)
    (e1, p1, st1, end1, oth1), (e2, p2, st2, end2, oth2), (e3, p3, st3, end3, _), (e4, p4, st4, end4, oth4) = SEC
    check('P1J: a secret "hatched from egg B" builds with the secrets module and passes the checks', not e1, e1)
    check('P1J: Watch it happen picks egg B by itself and the baby becomes the secret; on egg A it does not', p1 == pre(1) and end1 == 11 and oth1 != 11, (p1, end1, oth1))
    check('P1J: egg C grows its own baby (character 2) into a secret; the run picks egg C; on egg B it does not', p2 == pre(2) and end2 == 11 and oth2 != 11, (p2, st2, end2, oth2))
    check('P1J: a secret out of egg C\'s own baby (character 2, no egg condition): the run picks egg C by itself', p3 == pre(2) and end3 == 11, (p3, st3, end3))
    check('P2J: a secret "hatched from egg B": the run picks it and it happens; on egg A it does not', not e4 and end4 == 11 and oth4 != 11, (e4, end4, oth4))
    for n, ok, why in res: print(('PASS ' if ok else 'FAIL ') + n + ('' if ok else f'  - {why}'))
    k = sum(ok for _, ok, _ in res); print(f'{k}/{len(res)} egg checks pass'); sys.exit(0 if k == len(res) else 1)
