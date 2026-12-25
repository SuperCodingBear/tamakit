#!/usr/bin/env python3
# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Paths inside the secrets engine ("then" steps of a secret), in the emulator on P1J and P2J: a secret with a
condition of the secrets engine (no care mistakes as a baby) sends the pet down a set line, Marutchi -> Kuchitamatchi
-> character 11, one step per evolution, where the evolution table would go elsewhere; with one care mistake as a
baby it does not, and the table decides as on the toy. A path that starts later (from Marutchi, on a condition the
old secret_path module could not use: games played) is followed too. The old secret_path module is converted to the
same secret (tamakit/secret_engine.from_secret_path) and behaves the same."""
import os, sys
from concurrent.futures import ProcessPoolExecutor
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, REPO)
from tamakit.compiler import Compiler
from tamakit import emu, validate, checks, secret_engine as SE
from tamakit.emu import nib
ROMS = os.path.join(REPO, 'roms'); OUT = os.path.join(REPO, 'build', 'tmp'); os.makedirs(OUT, exist_ok=True)
PERFECT = {'secrets': [{'name': 'perfect line', 'character': 2, 'from': [1], 'conditions': [{'type': 'care_mistakes', 'during': 'this_stage', 'op': '==', 'value': 0}],
                        'then': [{'character': 4}, {'character': 11}]}]}
OLD = {'use': 'secret_path', 'params': {'name': 'perfect line', 'from': 1, 'conditions': {'care_mistakes_max': 0}, 'path': [{'character': 2, 'branch': 0}, {'character': 4, 'branch': 0}, {'character': 11}]}}


def build(base, mods, tag):
    p = {'format': 'tamakit-project/1', 'name': 'paths', 'target': 'emulator16', 'inputs': {'base': base}, 'modules': [{'use': 'bank1_tables'}] + mods + [{'use': 'rules'}]}
    c = Compiler(p, ROMS, REPO).build(); f = os.path.join(OUT, f'paths_{tag}_{base}.bin'); open(f, 'wb').write(c.rom_bytes())
    return f, [x['message'][:100] for x in validate.static(c) + checks.run_all(c, f) if x['severity'] == 'error']


EVOLVE = lambda t: [f'{t}:210=0', f'{t}:211=0', f'{t}:212=0']          # the evolution countdown runs out now


def line(f, mistake=False, extra=()):
    """the characters after each of three evolutions (hatched at about 317 s; evolutions forced at 340, 380, 420 s)"""
    pokes = EVOLVE(340) + EVOLVE(380) + EVOLVE(420) + (['335:042=1'] if mistake else []) + list(extra)
    r = emu.run(f, 450, [], pokes=pokes)['ram']
    return [nib(r[t], 0x5D) for t in (330, 370, 410, 445)]


def job(args):
    base, kind = args
    if kind == 'new':
        f, e = build(base, [{'use': 'secrets', 'params': PERFECT}], 'new')
        return kind, e, line(f), line(f, mistake=True)
    if kind == 'old':
        f, e = build(base, [OLD], 'old')
        return kind, e, line(f), line(f, mistake=True)
    if kind == 'conv':
        f, e = build(base, [{'use': 'secrets', 'params': {'secrets': [SE.from_secret_path(OLD['params'])]}}], 'conv')
        return kind, e, line(f), line(f, mistake=True)
    if kind == 'watch':        # Watch it happen on a path: the plan forces each later evolution; the run shows the whole line
        from tamakit import secret_run as SR, tables as T, bases
        f, e = build(base, [{'use': 'secrets', 'params': PERFECT}], 'new')
        W = bases.words(open(os.path.join(ROMS, {'P1J': 'P1J.orig.bin', 'P2J': 'P2J.orig.bin'}[base]), 'rb').read())
        c = Compiler({'format': 'tamakit-project/1', 'name': 'paths', 'target': 'emulator16', 'inputs': {'base': base}, 'modules': [{'use': 'bank1_tables'}, {'use': 'secrets', 'params': PERFECT}, {'use': 'rules'}]}, ROMS, REPO).build()
        P = SR.plan(PERFECT, 0, c.report()['notes'], T.CODECS['evolution'].decode(W))
        r = emu.run(f, P['secs'], P['presses'], pokes=P['pokes'])['ram']
        seen = []
        for x in r:
            ch = nib(x, 0x5D)
            if ch and (not seen or seen[-1] != ch): seen.append(ch)
        return kind, P['line'], P['expect'], seen
    if kind == 'games':        # a path from Marutchi on games played (2 or more as Marutchi): -> Maskutchi -> Oyajitchi
        d = {'secrets': [{'name': 'player', 'character': 7, 'from': [2], 'conditions': [{'type': 'games', 'during': 'this_stage', 'op': '>=', 'value': 2}], 'then': [{'character': 11}]}]}
        f, e = build(base, [{'use': 'secrets', 'params': d}], 'games')
        return kind, e, None, None


if __name__ == '__main__':
    res = []
    check = lambda n, ok, why='': res.append((n, bool(ok), why))
    conv = SE.from_secret_path(OLD['params'])
    check('the old secret_path module converts to a secret with "then" steps (its care limit as a secrets-engine condition on the same counter)',
          conv['character'] == 2 and conv['from'] == [1] and [s['character'] for s in conv['then']] == [4, 11]
          and conv['conditions'] == [{'type': 'care_mistakes', 'during': 'whole_life', 'op': '<=', 'value': 0}], conv)
    CONV = {'use': 'secrets', 'params': {'secrets': [conv]}}
    jobs = [(b, k) for b in ('P1J', 'P2J') for k in ('new', 'old')] + [('P1J', 'conv'), ('P1J', 'games'), ('P1J', 'watch')]
    with ProcessPoolExecutor(2) as ex: R = dict(zip(jobs, ex.map(job, jobs)))
    for base in ('P1J', 'P2J'):
        _, e, good, bad = R[(base, 'new')]
        check(f'{base}: a secret with "then" steps builds and passes the validator and play checks', not e, e)
        check(f'{base}: no care mistakes as a baby: Babytchi -> Marutchi -> Kuchitamatchi -> character 11, one step per evolution', good == [1, 2, 4, 11], good)
        check(f'{base}: one care mistake as a baby: the path is not taken; the table decides (not Kuchitamatchi then 11)', bad[1] == 2 and not (bad[2] == 4 and bad[3] == 11), bad)
        _, e2, good2, bad2 = R[(base, 'old')]
        check(f'{base}: the old secret_path module still builds and gives the same lines', not e2 and good2 == good and bad2 == bad, (e2, good2, bad2))
    _, e4, good4, bad4 = R[('P1J', 'conv')]
    check('P1J: the converted secret builds and gives the same lines as the old module', not e4 and good4 == R[('P1J', 'old')][2] and bad4 == R[('P1J', 'old')][3], (e4, good4, bad4))
    _, wl, wx, wseen = R[('P1J', 'watch')]
    check('Watch it happen on a path: the plan forces each later evolution, and the run shows the whole line (Marutchi, Kuchitamatchi, character 11)',
          wl == [2, 4, 11] and wx == 11 and wseen[-3:] == [2, 4, 11], (wl, wx, wseen))
    _, e3, *_ = R[('P1J', 'games')]
    check('P1J: a path starting later, on a condition secret_path could not use (games played), builds and passes', not e3, e3)
    for n, ok, why in res: print(('PASS ' if ok else 'FAIL ') + n + ('' if ok else f'  - {why}'))
    k = sum(ok for _, ok, _ in res); print(f'{k}/{len(res)} secret path checks pass'); sys.exit(0 if k == len(res) else 1)
