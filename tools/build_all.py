#!/usr/bin/env python3
# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Build every current product from the stock ROMs in roms/ and compare with the golden manifest.
The all-in-ones and the Sleep Z fixes are compiled from projects/*.json; the standalone Slots and Card Match
builds still come from their legacy builders / apply scripts.
usage: python3 tools/build_all.py [--update]   (--update rewrites goldens/manifest.json after a deliberate change)"""
import hashlib, json, os, shutil, subprocess, sys
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
L = os.path.join(REPO, 'legacy'); A = os.path.join(L, 'apply'); R = os.path.join(REPO, 'roms')
OUT = os.path.join(REPO, 'build', 'products'); DER = os.path.join(REPO, 'build', 'derived')
os.makedirs(OUT, exist_ok=True); os.makedirs(DER, exist_ok=True)
EN = {'P1-EN': 'Tamagotchi-P1-EN.bin', 'P1-JPtoEN': 'Tamagotchi-P1-JPtoEN.bin', 'P2-EN': 'Tamagotchi-P2-EN.bin',
      'P2-A-JPtoEN': 'Tamagotchi-P2-A-JPtoEN.bin', 'P2-B-JPtoEN': 'Tamagotchi-P2-B-JPtoEN.bin'}
JP = {'P1J': 'P1J.orig.bin', 'P2J': 'P2J.orig.bin'}
sys.path.insert(0, REPO)
from tamakit import policy
if policy.PUBLIC: EN = {}                     # the public copy builds from Bandai's own dumps only
BASES = {**JP, **EN}
def py(*a): subprocess.run([sys.executable, *a], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, cwd=REPO)
def o(n): return os.path.join(OUT, n)
STEPS = []      # (product name, callable)
def step(name):
    def d(f): STEPS.append((name, f)); return f
    return d
PROJ = os.path.join(REPO, 'projects'); PRJOUT = os.path.join(REPO, 'build', 'projects')
def project(name, *extra):
    py('-m', 'tamakit', 'build', os.path.join(PROJ, name + '.json'), '--out', PRJOUT, *extra)
# all-in-one builds: compiled from their project files (modules + placement lock)
@step('AllInOne_P1')
def _():
    if policy.PUBLIC: return                    # both all-in-ones are built on translation ROMs
    project('P1_AllInOne'); shutil.copy(os.path.join(PRJOUT, 'TamagotchiP1_AllInOne.bin'), o('TamagotchiP1_AllInOne.bin'))
@step('AllInOne_P2')
def _():
    if policy.PUBLIC: return
    project('P2_AllInOne'); shutil.copy(os.path.join(PRJOUT, 'TamagotchiP2_AllInOne.bin'), o('TamagotchiP2_AllInOne.bin'))
# standalone slots (all 7 bases)
@step('Slots_x7')
def _():
    py(f'{L}/game_slots.py', f'{R}/P1J.orig.bin', o('TamagotchiP1J_Slots.bin'))
    py(f'{L}/game_slots.py', f'{R}/P2J.orig.bin', o('TamagotchiP2J_Slots.bin'), 'p2')
    for k in [k for k in ('P1-EN', 'P1-JPtoEN') if k in EN]: py(f'{L}/game_slots_en.py', f'{R}/{EN[k]}', o(f'Tamagotchi{k.replace("-","")}_Slots.bin'.replace('P1JPtoEN', 'P1JPtoEN')), 'nofix')
    for k in [k for k in ('P2-EN', 'P2-A-JPtoEN', 'P2-B-JPtoEN') if k in EN]: py(f'{L}/game_slots_en.py', f'{R}/{EN[k]}', o(f'Tamagotchi{k.replace("-","",1).replace("-JPtoEN","_JPtoEN")}_Slots.bin'), 'p2')
# shipped patches, rebuilt through their hash-checked apply scripts
@step('SleepZfix_x7')
def _():
    for k in BASES:
        project(f'SleepZfix_{k}'); shutil.copy(os.path.join(PRJOUT, f'{k}_SleepZfix.bin'), o(f'{k}_SleepZfix.bin'))
@step('CardMatch')
def _():                         # with the baby only (decided 19 Dec: Card Match always includes the baby)
    py(f'{A}/apply_cardmatch_p1j.py', f'{R}/P1J.orig.bin', o('P1J_CardMatch_baby.bin'))
    for k in [k for k in ('P1-EN', 'P1-JPtoEN') if k in EN]: py(f'{A}/apply_cardmatch_en.py', f'{R}/{EN[k]}', o(f'{k}_CardMatch_baby.bin'))
    for k in [k for k in ('P2J', 'P2-EN', 'P2-A-JPtoEN', 'P2-B-JPtoEN') if k in BASES]: py(f'{A}/apply_cardmatch_p2.py', f'{R}/{BASES[k]}', o(f'{k}_CardMatch_baby.bin'))
def sha(p): return hashlib.sha256(open(p, 'rb').read()).hexdigest()
def main():
    upd = '--update' in sys.argv
    for name, f in STEPS:
        try: f()
        except subprocess.CalledProcessError as e:
            print(f'FAILED  {name}: {e.stderr.decode(errors="replace").strip().splitlines()[-1:]}'); sys.exit(1)
    got = {n: sha(os.path.join(OUT, n)) for n in sorted(os.listdir(OUT)) if n.endswith('.bin')}
    gp = os.path.join(REPO, 'goldens', 'manifest.json')
    if upd or not os.path.exists(gp):
        os.makedirs(os.path.dirname(gp), exist_ok=True); json.dump(got, open(gp, 'w'), indent=1); print(f'wrote {len(got)} goldens'); return
    want = json.load(open(gp)); bad = 0
    for n in sorted(set(want) | set(got)):
        s = 'ok' if want.get(n) == got.get(n) else ('MISSING' if n not in got else 'NEW' if n not in want else 'CHANGED')
        if s != 'ok': bad += 1; print(f'{s:8s} {n}')
    print(f'{len(got)} products, {bad} differ from goldens'); sys.exit(1 if bad else 0)
if __name__ == '__main__': main()
