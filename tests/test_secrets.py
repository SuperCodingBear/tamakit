#!/usr/bin/env python3
# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Secret engine (modules/secrets.py, tamakit/secret_engine.py), in the emulator. Characters 9-11 stand in for
secrets so the checks need no roster. On P1J, and the same designs on P2J:
- scenario A: a rare meal on the first hunger call of an eligible child, 15 (or 2) minutes; eaten -> the secret at
  a set age; never fed, fed too late, or ineligible (3 care mistakes) -> no secret; its picture replaces the meal's;
- scenario B: mistakes early, then a perfect stage with no snacks -> the secret; each single failure -> stock;
- scenario C: one teen, two secrets: timer ran out by day -> one, while asleep (evolves on waking) -> the other;
- lights left on overnight counted (turned off: not);
- generations: the previous pet and a "reached" count carry over the reset after death;
- sanity bounds: contradictions and impossible designs refused in words."""
import os, sys
from concurrent.futures import ProcessPoolExecutor
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, REPO)
from tamakit.compiler import Compiler
from tamakit import validate, checks, emu, secret_engine as SE
from tamakit.emu import menu, nib

ROMS = os.path.join(REPO, 'roms'); OUT = os.path.join(REPO, 'build', 'tmp'); os.makedirs(OUT, exist_ok=True)
EVO = lambda t: [f'{t}:210=0', f'{t}:211=0', f'{t}:212=0']
CLOCK = lambda t, h, m: [f'{t}:015={h >> 4:X}', f'{t}:014={h & 15:X}', f'{t}:013={m // 10}', f'{t}:012={m % 10}', f'{t}:011=4']
FEED = lambda t: menu(t, 1, ('M', 2))
SNACK = lambda t: menu(t, 1, ('L', 1), ('M', 2))
RESET = ['530:LR:1.5', '535:M'] + [f'{540 + 0.6 * i:.1f}:L' for i in range(10)] + ['550:R']

A = lambda mins: {'rare_meal': {'from': [2], 'conditions': [{'type': 'care_mistakes', 'during': 'whole_life', 'op': '<=', 'value': 2}],
                                'hunger_call': {'pick': 'nth', 'n': 1}, 'minutes': mins},
                  'secrets': [{'name': 'Star', 'character': 11, 'from': [2, 3, 4], 'trigger': {'type': 'time', 'minutes_alive': 6},
                               'conditions': [{'type': 'rare_meal', 'value': True}]}]}
B = {'secrets': [{'name': 'Turnaround', 'character': 11, 'from': [3, 4], 'conditions': [
        {'type': 'care_mistakes', 'during': 'earlier_stages', 'op': '>=', 'value': 2},
        {'type': 'care_mistakes', 'during': 'this_stage', 'op': '==', 'value': 0},
        {'type': 'snacks', 'during': 'this_stage', 'op': '==', 'value': 0}]}]}
C = {'secrets': [{'name': 'Sun', 'character': 11, 'from': [3], 'conditions': [{'type': 'evolves_at', 'value': 'day'}]},
                 {'name': 'Moon', 'character': 9, 'from': [3], 'conditions': [{'type': 'evolves_at', 'value': 'night'}]}]}
L = {'secrets': [{'name': 'Owl', 'character': 11, 'from': [2], 'conditions': [{'type': 'lights_on_nights', 'during': 'this_stage', 'op': '>=', 'value': 1}]}]}
D = {'secrets': [{'name': 'Disciplined', 'character': 11, 'from': [3, 4], 'conditions': [       # the app's quick secret
        {'type': 'care_mistakes', 'during': 'this_stage', 'op': '<=', 'value': 0}, {'type': 'discipline_meter', 'op': '>=', 'value': 3}]}]}
E = {'secrets': [{'name': 'Second', 'character': 11, 'from': [{'character': 4, 'branch': 5}], 'conditions': []}]}   # one branch's teen only
G = {'secrets': [{'name': 'Heir', 'character': 11, 'from': [1], 'conditions': [{'type': 'previous_pet', 'character': 11}]},
                 {'name': 'Line', 'character': 10, 'from': [1], 'conditions': [{'type': 'generations_reached', 'character': 2, 'op': '>=', 'value': 1}]}]}


def build(design, base, name):
    p = {'format': 'tamakit-project/1', 'name': name, 'target': 'emulator16', 'inputs': {'base': base},
         'modules': [{'use': 'bank1_tables'}, {'use': 'secrets', 'params': design}, {'use': 'rules'}]}
    c = Compiler(p, ROMS, REPO).build(); f = os.path.join(OUT, f'sec_{name}_{base}.bin'); open(f, 'wb').write(c.rom_bytes())
    V = {n.split()[1].rstrip(':'): int(n.split('RAM ')[1][:5], 16) for m, n in c.notes if m == 'rules' and n.startswith('variable ')}
    e = [x['message'][:120] for x in validate.static(c) + checks.run_all(c, f) if x['severity'] == 'error']
    return f, V, e


def chars(f, secs, presses, pokes, at):
    R = emu.run(f, secs, presses, pokes=pokes)['ram']; return [nib(R[t], 0x5D) for t in at], R


def scenario(job):
    name, base = job; out = []; rec = lambda n, ok, d='': out.append((f'{base}: {n}', bool(ok), d))
    if name == 'A':
        f, V, e = build(A(15), base, 'A'); rec('scenario A builds and passes the play checks', not e, e)
        for k, (pk, pr, want) in {'rare meal eaten on the first hunger call -> secret at 6 minutes alive': (EVO(350) + ['380:040=0'], FEED(390), 11),
                                  'never fed it -> stock': (EVO(350) + ['380:040=0'], [], 2),
                                  '3 care mistakes: no rare meal -> stock': (EVO(350) + ['346:042=3', '380:040=0'], FEED(390), 2)}.items():
            ch, R = chars(f, 760, pr, pk, (349, 375, 758)); rec(k, ch[-1] == want, f'{ch} rm_state {nib(R[700], V["rm_state"])}')
        F = emu.run(f, 400, FEED(390), pokes=EVO(350), frames=True, shotstep=4096)['ram']
        S = emu.run(os.path.join(ROMS, 'P1J.orig.bin' if base == 'P1J' else 'P2J.orig.bin'), 400, FEED(390), pokes=EVO(350), frames=True, shotstep=4096)['ram']
        left = lambda fr: [fr[y * 32: y * 32 + 12] for y in range(16)]
        k = [i for i in range(8 * 392, 8 * 398) if left(F[i]) != left(S[i])]
        rec('the rare food is drawn in place of the meal (frames differ only beside the pet while eating)', len(k) >= 8, f'{len(k)} frames')
        f, V, e = build(A(2), base, 'A2')
        ch, R = chars(f, 560, FEED(520), EVO(350), (370, 540))
        rec('a 2-minute window closes unfed (state 3), a meal after it is a plain meal', nib(R[540], V['rm_state']) == 3, [nib(R[t], V['rm_state']) for t in (370, 420, 480, 540)])
    if name == 'B':
        f, V, e = build(B, base, 'B'); rec('scenario B builds and passes the play checks', not e, e)
        for k, (pk, pr, want) in {'2 early mistakes, a perfect teen with no snacks -> secret': (['346:042=2'] + EVO(350) + EVO(380) + EVO(420), [], 11),
                                  'no early mistakes -> stock': (EVO(350) + EVO(380) + EVO(420), [], None),
                                  'a mistake as a teen -> stock': (['346:042=2'] + EVO(350) + EVO(380) + ['400:042=3'] + EVO(420), [], None),
                                  'a snack as a teen -> stock': (['346:042=2'] + EVO(350) + EVO(380) + EVO(420), SNACK(395), None)}.items():
            ch, R = chars(f, 460, pr, pk, (349, 375, 415, 455))
            rec(k, ch[-1] == want if want else ch[-1] != 11 and ch[-1] >= 5, ch)
    if name == 'E':
        f, V, e = build(E, base, 'E'); rec('a secret from one branch\'s teen (4 on branch 5) builds and passes the play checks', not e, e)
        for k, (pk, want) in {'teen 4 on branch 5 (3+ care, 3+ discipline mistakes as a child) -> secret': (EVO(350) + ['378:042=3', '378:051=3'] + EVO(380) + EVO(420), 11),
                              'teen 4 on branch 4 (3+ care, fewer discipline mistakes) -> stock': (EVO(350) + ['378:042=3', '378:051=0'] + EVO(380) + EVO(420), None)}.items():
            ch, R = chars(f, 460, [], pk, (349, 375, 415, 455))
            rec(k, ch[2] == 4 and (ch[-1] == want if want else ch[-1] not in (11, 4)), f'{ch} branch at 415: {nib(R[415], 0x50)}')
        rec('the sentence names the branch', 'on branch 5' in SE.describe(E['secrets'][0], ['', '', '', '', 'Kuchi']), SE.describe(E['secrets'][0], ['', '', '', '', 'Kuchi']))
    if name == 'D':
        f, V, e = build(D, base, 'D'); rec('care + discipline secret builds and passes the play checks', not e, e)
        for k, (pk, want) in {'no care mistakes as a teen, discipline 75% -> secret': (EVO(350) + EVO(380) + ['400:043=C'] + EVO(420), 11),
                              'discipline 100% -> secret': (EVO(350) + EVO(380) + ['400:043=F'] + EVO(420), 11),
                              'discipline 50% -> stock': (EVO(350) + EVO(380) + ['400:043=8'] + EVO(420), None),
                              'discipline 75% but a care mistake as a teen -> stock': (EVO(350) + EVO(380) + ['400:043=C', '401:042=1'] + EVO(420), None)}.items():
            ch, R = chars(f, 460, [], pk, (349, 375, 415, 455))
            rec(k, ch[-1] == want if want else ch[-1] != 11 and ch[-1] >= 5, ch)
        txt = SE.describe(D['secrets'][0], [])
        rec('the sentence reads the discipline in percent', 'discipline at least 75%' in txt, txt)
    if name == 'C':
        f, V, e = build(C, base, 'C'); rec('scenario C builds and passes the play checks', not e, e)
        ch, _ = chars(f, 560, [], EVO(350) + EVO(380) + EVO(420), (455,)); rec('the teen timer runs out by day -> the day secret', ch == [11], ch)
        ch, R = chars(f, 560, [], EVO(350) + EVO(380) + CLOCK(400, 20, 59) + EVO(460) + CLOCK(490, 8, 59), (455, 485, 555))
        rec('it runs out asleep -> evolves on waking into the night secret', ch == [3, 3, 9], f'{ch} asleep {nib(R[470], 0x4A) >> 3}')
    if name == 'L':
        f, V, e = build(L, base, 'L'); rec('lights design builds and passes the play checks', not e, e)
        pk = EVO(350) + CLOCK(380, 19, 59) + CLOCK(470, 8, 59) + EVO(520)
        ch, _ = chars(f, 580, [], pk, (570,)); rec('lights left on all night -> secret', ch == [11], ch)
        ch, _ = chars(f, 580, menu(420, 2, ('L', 1), ('M', 1)), pk, (570,)); rec('lights turned off at night -> stock', ch == [3], ch)
    if name == 'G':
        f, V, e = build(G, base, 'G'); rec('generations design builds and passes the play checks', not e, e)
        for k, (pk, want) in {'the previous pet was 11 -> the new baby becomes 11': (['360:05D=B', '380:05C=6'], 11),
                              'the previous pet reached 2 -> the new baby becomes 10': (EVO(350) + ['380:05C=6'], 10),
                              'the previous pet died a baby -> stock': (['380:05C=6'], 2)}.items():
            ch, R = chars(f, 1000, RESET, pk + EVO(800), (500, 990)); rec(k, ch == [0, want], f'{ch} memory {R[990][0x278:0x280]}')
    if name == 'N':                                          # the condition catalogue (20 Dec, second round)
        one = lambda conds, frm=(2,): {'secrets': [{'character': 11, 'from': list(frm), 'conditions': conds}]}
        def got(design, pr, pk, secs=470, at=465, nm='N'):
            f, V, e = build(design, base, nm); R = emu.run(f, secs, pr, pokes=pk)['ram']; return nib(R[at], 0x5D), V, R, e
        ch, V, R, e = got(one([{'type': 'games', 'during': 'this_stage', 'op': '>=', 'value': 2}]),
                          menu(360, 3) + [f'{361 + 0.8 * i:.1f}:{"LM"[i % 2]}' for i in range(60)] + ['412:R', '413:R'], EVO(350) + EVO(430), nm='Ng')
        rec('games played: two stock games as a child -> secret (builds and passes the play checks)', ch == 11 and not e, f'{ch} {e}')
        ch, *_ = got(one([{'type': 'games', 'during': 'this_stage', 'op': '>=', 'value': 2}]), [], EVO(350) + EVO(430), nm='Ng')
        rec('games played: none -> stock', ch == 3, ch)
        K = one([{'type': 'button_code', 'code': 'ABACABB', 'during': 'egg'}], (1,))
        f, V, e = build(K, base, 'Nk'); seen = []
        for gap in (0.6, 0.8, 1.2, 1.5, 2.0, 3.0):          # any rhythm: B on the egg stops the key reads for about 2 s
            R = emu.run(f, 380, [f'{100 + gap * i:.1f}:{k}' for i, k in enumerate('LMLRLMM')], pokes=EVO(350))['ram']; seen.append((gap, nib(R[375], 0x5D)))
        rec('button code A B A C A B B pressed on the egg, 0.6-3 s apart -> the baby grows into the secret every time', all(c == 11 for _, c in seen) and not e, f'{seen} {e}')
        ch, *_ = got(K, [f'{100 + 1.5 * i:.1f}:{k}' for i, k in enumerate('LMLRLML')], EVO(350), 380, 375, 'Nk')
        rec('one wrong press in the code -> stock', ch == 2, ch)
        ch, *_ = got(K, [f'{360 + 1.5 * i:.1f}:{k}' for i, k in enumerate('LMLRLMM')] + ['372:R', '373:R'], EVO(350) + EVO(400), 440, 435, 'Nk')
        rec('the same code after hatching does not count for "before the egg hatches"', ch != 11, ch)
        Cu = one([{'type': 'cures', 'during': 'this_stage', 'op': '>=', 'value': 1}])
        sick = EVO(350) + ['380:20D=0', '380:20E=0', '380:20F=0'] + EVO(430)
        ch, *_ = got(Cu, [x for t in (392, 412) for x in menu(t, 4, ('M', 3))], sick, nm='Nc')
        rec('nursed back to health (sick, two doses of medicine) -> secret', ch == 11, ch)
        ch, *_ = got(Cu, menu(392, 4, ('M', 3)), sick, nm='Nc')
        rec('one dose (still sick) -> stock', ch != 11, ch)
        ch, *_ = got(one([{'type': 'cleanings', 'during': 'this_stage', 'op': '>=', 'value': 1}]), menu(372, 5, ('M', 3)), EVO(350) + ['370:04D=1'] + EVO(430), nm='Nl')
        rec('poop cleaned up -> secret', ch == 11, ch)
        ch, *_ = got(one([{'type': 'cleanings', 'during': 'this_stage', 'op': '>=', 'value': 1}]), [], EVO(350) + ['370:04D=1'] + EVO(430), nm='Nl')
        rec('poop left -> stock', ch != 11, ch)
        S2 = one([{'type': 'scoldings', 'during': 'this_stage', 'op': '==', 'value': 1}, {'type': 'hunger_hearts', 'op': '<=', 'value': 1}])
        ch, V, R, e = got(S2, menu(385, 7, ('M', 2)), EVO(350) + ['380:05C=3'] + EVO(430), nm='Ns')
        rec('scolded once when it called for nothing, and hungry (0-1 hearts) -> secret; one scolding counts once', ch == 11, f'{ch} scoldings {nib(R[428], V["scoldings_this"])}')
        ch, *_ = got(S2, [], EVO(350) + ['380:05C=3'] + EVO(430), nm='Ns')
        rec('the call ignored -> stock', ch != 11, ch)
        ch, *_ = got(S2, menu(385, 7, ('M', 2)) + [x for t in (395, 402, 409, 416) for x in menu(t, 1, ('M', 2))], EVO(350) + ['380:05C=3'] + EVO(430), nm='Ns')
        rec('scolded but fed to 2+ hearts -> stock', ch != 11, ch)
        Pf = one([{'type': 'prefers', 'value': 'snacks_over_meals'}])
        ch, *_ = got(Pf, menu(370, 1, ('L', 1), ('M', 2)) + menu(385, 1, ('M', 2)) + menu(400, 1, ('L', 1), ('M', 2)), EVO(350) + EVO(430), nm='Np')
        rec('more snacks than meals (2 to 1) -> secret', ch == 11, ch)
        ch, *_ = got(Pf, menu(370, 1, ('M', 2), ('R', 4), ('R', 1)) + menu(385, 1, ('L', 1), ('M', 2)), EVO(350) + EVO(430), nm='Np')   # leave the food menu between feeds
        rec('one meal, one snack -> stock', ch != 11, ch)
    return out


bad = [({'secrets': [{'character': 11, 'from': [3], 'conditions': [{'type': 'care_mistakes', 'op': '<=', 'value': 1}, {'type': 'care_mistakes', 'op': '>=', 'value': 3}]}]}, 'contradict'),
       ({'secrets': [{'character': 12, 'from': [3]}]}, 'roster'),
       ({'secrets': [{'character': 11, 'from': [3], 'conditions': [{'type': 'rare_meal'}]}]}, 'no rare meal'),
       ({'secrets': [{'character': 11, 'from': [3], 'trigger': {'type': 'time', 'minutes_alive': 30}, 'conditions': [{'type': 'evolves_at', 'value': 'night'}]}]}, 'hour'),
       ({'secrets': [{'character': 11, 'from': [11]}]}, 'itself'),
       ({'rare_meal': {'hunger_call': {'pick': 'random', 'of': 9}}}, '1-4'),
       ({'secrets': [{'character': 11, 'from': [1], 'conditions': [{'type': 'button_code', 'code': 'ABD'}]}]}, 'A, B and C'),
       ({'secrets': [{'character': 11, 'from': [1], 'conditions': [{'type': 'hunger_hearts', 'op': '>=', 'value': 5}]}]}, '0-4'),
       ({'secrets': [{'character': 11, 'from': [1], 'conditions': [{'type': 'prefers', 'value': 'sweets'}]}]}, 'snacks_over_meals')]
res = []
for d, word in bad:
    try: SE.check(d, set(range(1, 12))); res.append((f'refused: {word}', False, 'accepted'))
    except SE.DesignError as e: res.append((f'refused in words ({word})', word in str(e), str(e)))
w = SE.check({'secrets': [{'character': 11, 'from': [3], 'trigger': {'type': 'time', 'minutes_alive': 30}}]}, set(range(1, 12)))
res.append(('a timed secret with no conditions: warned (every pet would get it)', any('every pet' in x for x in w), w))
for r in res: print('PASS' if r[1] else 'FAIL', r[0], '' if r[1] else f'- {r[2]}', flush=True)
jobs = [(n, b) for b in ('P1J', 'P2J') for n in 'ABCDELGN']
with ProcessPoolExecutor(2) as ex:
    for out in ex.map(scenario, jobs):
        for r in out: print('PASS' if r[1] else 'FAIL', r[0], '' if r[1] else f'- {r[2]}', flush=True); res.append(r)
k = sum(1 for r in res if r[1]); print(f'{k}/{len(res)} secret engine checks pass')
sys.exit(0 if k == len(res) else 1)
