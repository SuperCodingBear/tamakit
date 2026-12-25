#!/usr/bin/env python3
# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Every module on every base it says it supports (M11): a project with the module (with example settings where it
needs them) and the modules it requires is built for 12 KB, or 16 KB when it needs the room. Each build that is
made must pass the validator and the play checks, including the module's own checks. A build the kit refuses
must say why in plain words (no crash). Writes build/matrix/matrix.json and prints the table.
usage: python3 tests/test_matrix.py [--jobs N]"""
import json, os, sys, traceback
from multiprocessing import Pool
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, REPO)
OUT = os.path.join(REPO, 'build', 'matrix')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import bases_here as H
BASES = H.bases('P1J', 'P1-EN', 'P1-EN-retail', 'P1-JPtoEN', 'P2J', 'P2-EN', 'P2-A-JPtoEN', 'P2-B-JPtoEN')   # those in roms/ (and allowed here)


def example_params(mid, W, fam):
    """settings that make each module do something visible"""
    from tamakit import sprites as S, tables as T
    if mid == 'sprites':
        ps = S.poses(W); fr = [[r[::-1] for r in S.frame(W, t, b)] for t, b in ps[1]]       # the baby, mirrored
        return {'characters': {'1': {'frames': fr}}}
    if mid == 'tables':
        st = T.CODECS['settings'].decode(W); rec = next(r for r in st['characters'] if 'same_as' not in r and r['character'] == 2)
        rec['hunger_interval_min'] = max(1, rec['hunger_interval_min'] // 2); return {'settings': st}
    if mid == 'sounds': return {'jingles': {'rise': 'D6:3 F6:3 G#6:3 C7:3 D7:3 F7:3 G#7:3 C8:6'}, 'events': {'evolve': 'rise'}}
    if mid == 'menus':
        return {'icons': {'lights': 'list:lights'}, 'lists': {'lights': {'entries': [{'text': 'ON', 'do': 'lights_on'}, {'text': 'OFF', 'do': 'lights_off'}]}}}
    if mid == 'rules':
        return {'vars': {'meals': 1}, 'rules': [{'name': 'count meals', 'when': 'fed_meal', 'then': [{'add': 'var:meals', 'value': 1}]}]}
    if mid == 'secret_path':                    # a baby with no care mistakes and no snacks: Marutchi-line child -> teen 3 -> adult 7
        return {'name': 'perfect baby', 'from': 1, 'conditions': {'care_mistakes_max': 0, 'snacks_max': 0},
                'path': [{'character': 2, 'branch': 1}, {'character': 3, 'branch': 3}, {'character': 7, 'branch': 15}]}
    if mid == 'secrets':                        # a rare meal and a secret it leads to, plus a night secret
        return {'rare_meal': {'from': [2], 'minutes': 15},
                'secrets': [{'name': 'rare', 'character': 11, 'from': [2, 3], 'trigger': {'type': 'time', 'minutes_alive': 120}, 'conditions': [{'type': 'rare_meal'}]},
                            {'name': 'night', 'character': 9, 'from': [3], 'conditions': [{'type': 'evolves_at', 'value': 'night'}]}]}
    if mid == 'roster':                         # character C: character 7 upside down (new tiles), its settings and moves
        ps = S.poses(W); return {'characters': {'C': {'name': 'FLIP7', 'copy_of': 7, 'frames': [S.frame(W, t, b)[::-1] for t, b in ps[7]]}}}
    if mid == 'minigame': return {'program': os.path.join(REPO, 'games', 'examples', 'react.json')}
    return {}


def project(base, mid, roomy=False):
    from tamakit import modules as M
    from tamakit.compiler import _scan_roms
    W, info = _scan_roms(os.path.join(REPO, 'roms'))[base]
    fam = info['family']; mods = M.all_modules()
    need, order = [], []
    def add(x):
        if x in need: return
        for r in mods[x].requires: add(r)
        need.append(x)
    add(mid)
    if mid in ('game_menu', 'cards_hilo', 'slots', 'cards_p2', 'guess_p1'):     # the game menu as shipped has all the shipped games
        for g in (('cards_hilo', 'slots') if fam == 'P1' else ('slots', 'cards_p2', 'guess_p1')): add(g)
    if mid == 'minigame': need.insert(need.index('minigame'), 'game_menu') if 'game_menu' not in need else None
    if roomy:                                   # what a user adds for room (the refusals say so)
        if fam == 'P1' and 'bank1_tables' not in need: need.insert(0, 'bank1_tables')
        if fam == 'P2' and 'p2_two_eggs' not in need and 'bank1_tables' not in need: need.insert(0, 'bank1_tables')
    # the kit's order (docs/PROJECT_FORMAT.md): content first, then layout modules, then what builds on them
    ORDER = ['no_lcd_test', 'sprites', 'tables', 'overlay_repack', 'bank1_tables', 'sounds', 'two_eggs', 'p2_two_eggs', 'overlays_bank1', 'sleepz_fix', 'helpers',
             'game_menu', 'menus', 'cards_hilo', 'cards_p2', 'slots', 'guess_p1', 'minigame', 'p2_baby_eat_fix', 'baby_sunfix', 'poop_sickness', 'secret_path', 'secrets', 'rules', 'roster']
    need.sort(key=lambda x: ORDER.index(x) if x in ORDER else 99)
    entries = []
    for x in need:
        e = {'use': x}
        prm = example_params(x, W, fam) if x == mid else ({'page': 'bank1'} if x == 'sounds' else {})
        if x == 'game_menu' and mid == 'minigame': prm = {'games': ['stock', 'stock', 'stock', 'MG_react'] if fam == 'P1' else ['stock', 'stock', 'stock', 'MG_react']}
        if prm: e['params'] = prm
        entries.append(e)
    if mid == 'sounds' and roomy: entries[[e['use'] for e in entries].index('sounds')].setdefault('params', {})['page'] = 'bank1'
    inputs = {'base': base}
    if 'p2_two_eggs' in need: inputs['egg_b'] = 'P2-B-JPtoEN'
    if 'guess_p1' in need: inputs['p1'] = H.b('P1-EN')
    if 'two_eggs' in need: inputs['egg_b'] = 'P1-JPtoEN'
    return {'format': 'tamakit-project/1', 'name': f'matrix {base} {mid}', 'target': 'emulator16' if roomy else 'real12', 'inputs': inputs, 'modules': entries}


def run(job):
    base, mid = job
    from tamakit.compiler import Compiler, BuildError
    from tamakit import validate, checks
    os.makedirs(OUT, exist_ok=True)
    out = dict(base=base, module=mid)
    try:
        for roomy in (False, True):             # 12 KB as it is; else 16 KB with the room-making modules
            p = project(base, mid, roomy)
            try: c = Compiler(p, os.path.join(REPO, 'roms'), REPO).build(); break
            except BuildError as e:
                msg = str(e)
                if not roomy: continue
                out.update(result='refused', message=msg.splitlines()[0][:200], target=p['target'], modules=[e['use'] for e in p['modules']]); return out
        c.findings = validate.static(c)
        rom = os.path.join(OUT, f'{base}_{mid}.bin'); open(rom, 'wb').write(c.rom_bytes())
        F = c.findings + checks.run_all(c, rom)
        s = validate.summary(F)
        out.update(result='pass' if not s['error'] else 'FAIL', target=p['target'], modules=[e['use'] for e in p['modules']], fits=c.report()['size']['fits_real_hardware'],
                   errors=[f"{f['rule']}: {f['message']}" for f in F if f['severity'] == 'error'][:5], warnings=s['warning'])
    except Exception as e:
        out.update(result='CRASH', message=f'{type(e).__name__}: {e}', trace=traceback.format_exc()[-600:])
    return out


def main():
    from tamakit import modules as M
    from tamakit.compiler import _scan_roms
    jobs_n = int(sys.argv[sys.argv.index('--jobs') + 1]) if '--jobs' in sys.argv else (os.cpu_count() or 2)
    found = _scan_roms(os.path.join(REPO, 'roms'))
    jobs = []
    for b in BASES:
        fam = found[b][1]['family']
        for mid, m in sorted(M.all_modules().items()):
            if m.families and fam not in m.families: continue
            if getattr(m, 'bases', None) and b not in m.bases: continue
            jobs.append((b, mid))
    with Pool(jobs_n) as pool: R = pool.map(run, jobs, chunksize=1)
    os.makedirs(OUT, exist_ok=True); json.dump(R, open(os.path.join(OUT, 'matrix.json'), 'w'), indent=1)
    mods = sorted({r['module'] for r in R})
    print(f"{'module':16s}" + ''.join(f'{b:>12s}' for b in BASES))
    for mid in mods:
        row = f'{mid:16s}'
        for b in BASES:
            r = next((x for x in R if x['base'] == b and x['module'] == mid), None)
            row += f"{'-' if r is None else (r['result'] + ('' if r['result'] != 'pass' else ('' if r.get('fits') else '*'))):>12s}"
        print(row)
    print('(* = needed the 16 KB emulator target)')
    bad = [r for r in R if r['result'] in ('FAIL', 'CRASH')]
    for r in R:
        if r['result'] != 'pass': print(f"{r['base']:12s} {r['module']:16s} {r['result']}: {r.get('message') or '; '.join(r.get('errors', []))}")
    n = len(R) - len(bad); print(f'{n}/{len(R)} module x base combinations build and pass or are refused with a reason')
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
