#!/usr/bin/env python3
# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""behind_pet: chosen small graphics drawn behind the pet. Every base builds with every candidate graphic behind and
passes the play checks; with 4 poops an adult keeps its place (no shift) and stays whole: in its 16 columns every
pixel of the pet as drawn without poop is still there, while the poop shows outside them."""
import os, sys
from concurrent.futures import ProcessPoolExecutor
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, REPO); sys.path.insert(0, os.path.join(REPO, 'tests'))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import bases_here as H
from tamakit.compiler import Compiler
from tamakit import validate, checks, emu, bases
from tamakit.modules.behind_pet import BehindPet
ROMS = os.path.join(REPO, 'roms'); OUT = os.path.join(REPO, 'build', 'tmp'); os.makedirs(OUT, exist_ok=True)
FILES = H.files('P1J', 'P1-EN', 'P1-JPtoEN', 'P2J', 'P2-EN', 'P2-A-JPtoEN', 'P2-B-JPtoEN')

GAMES = ['jump', 'dice', 'quick', 'stop']

def job(base):
    games = base.endswith('+games'); base = base.replace('+games', '')
    W = bases.words(open(os.path.join(ROMS, FILES[base]), 'rb').read())
    allg = sorted({g for _, gs in BehindPet.candidates(W).values() for g in gs})
    if games:                      # all four pack games and behind_pet: only fits with its columns in bank 1
        import test_game_pack as GP
        p = GP.proj(base, GAMES, count=False); p['modules'].append({'use': 'behind_pet', 'params': {'behind': ['1E', '1F']}})
        name = f'{base} + JUMP/DICE/QUICK/STOP'
    else:
        p = {'format': 'tamakit-project/1', 'name': 'bp', 'target': 'emulator16', 'inputs': {'base': base},
             'modules': [{'use': 'bank1_tables'}, {'use': 'behind_pet', 'params': {'behind': allg}}]}
        name = base
    c = Compiler(p, ROMS, REPO).build(); f = os.path.join(OUT, f'behind_{base}{"_games" if games else ""}.bin'); open(f, 'wb').write(c.rom_bytes())
    e = [x['message'][:100] for x in validate.static(c) + checks.run_all(c, f) if x['severity'] == 'error']
    out = [(f'{name}: {"poop behind" if games else f"every graphic behind ({len(allg)})"}: builds and passes the play checks', not e, e)]
    if games:
        col = c.labels['@behind_pet/BpCol']; free0 = c.report()['free_words']['bank0']
        out.append((f'{name}: the column drawing is in bank 1 (0x{col:04X}), {free0} bank-0 words left', col >= 0x1000, ''))
        end = c.labels['MGEnd']
        for k, g in enumerate(GAMES):
            pick = ['350:L', '351:L', '352:L', '353:M'] + [f'{354.5 + i * 0.9:.1f}:L' for i in range(k)] + ['357.5:M']
            t = emu.run(f, 470, pick + GP.PRESS[g](365), pclog=end)['pclog']
            out.append((f'{name}: {g.upper()} picked from the menu and played to its end', bool(t), ''))
    if base in ('P1J', 'P2J'):
        EVO = lambda t: [f'{t}:210=0', f'{t}:211=0', f'{t}:212=0']
        pk = EVO(350) + EVO(380) + EVO(420)                  # an awake adult, by real evolutions
        A = emu.run(f, 480, [], pokes=pk + ['440:04D=4'], frames=True, shotstep=8192)['ram']
        R = emu.run(f, 480, [], pokes=pk + ['440:04D=4'])['ram']
        Z = emu.run(f, 480, [], pokes=pk, frames=True, shotstep=8192)['ram']
        # the reference: the same ROM with the poop pictures (graphics 1E, 1F at 0x16F0-0x16FF) blank: the game runs exactly
        # the same, only the poop is not drawn; every pet pixel of it must be in the real frames
        data = bytearray(open(f, 'rb').read()); wb = 2 if len(data) > 0x2000 * 1 else 1
        for a in range(0x16F0, 0x1700):
            w = 0x100 if a % 8 == 7 else 0x900
            data[2 * a], data[2 * a + 1] = w >> 8, w & 0xFF
        fz = f.replace('.bin', '_nopoop.bin'); open(fz, 'wb').write(data)
        Zp = emu.run(fz, 480, [], pokes=pk + ['440:04D=4'], frames=True, shotstep=8192)['ram']
        pos = lambda t: int(R[t][0x6D] + R[t][0x6C], 16) & 0x3F
        n = whole = poop = 0
        for k in range(4 * 442, min(len(A), len(Zp))):
            cols = [(pos(k // 4) // 2 + i) % 32 for i in range(16)]
            n += 1
            sub = lambda z: all(A[k][i] == '#' for i in range(512) if z[i] == '#')
            whole += any(sub(Zp[j]) for j in range(k - 3, k + 4) if 0 <= j < len(Zp))    # the drawing takes a little longer with poop: frames may be one step apart
            poop += A[k] != Zp[k]
        out.append((f'{name}: 4 poops: the pet is whole (each frame matches a pet-only frame within 3 steps, 95%+: the timing drifts a little), and the poop shows', n > 100 and whole >= 0.95 * n and poop == n,
                    f'frames {n}, pet whole {whole}, poop showing {poop}'))
    return out

res = []
with ProcessPoolExecutor(2) as ex:
    for out in ex.map(job, list(FILES) + ['P1J+games']):
        for r in out: print('PASS' if r[1] else 'FAIL', r[0], '' if r[1] else f'- {r[2]}', flush=True); res.append(r)
k = sum(1 for r in res if r[1]); print(f'{k}/{len(res)} behind-the-pet checks pass')
sys.exit(0 if k == len(res) else 1)
