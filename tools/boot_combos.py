#!/usr/bin/env python3
# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Power on a ROM with every button combination held (3 s), then press A, B, C a few times.
Reports, per combination, which code ran that a plain boot never runs, and whether the screen differs.
usage: python3 tools/boot_combos.py ROM..."""
import os, subprocess, sys, hashlib
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); EMU = os.path.join(REPO, 'build', 'emu', 'tamacov')
TMP = os.path.join(REPO, 'build', 'tmp', 'boot'); os.makedirs(TMP, exist_ok=True)
COMBOS = ['', 'L', 'M', 'R', 'LM', 'LR', 'MR', 'LMR']
NAME = dict(L='A', M='B', R='C')
def run(rom, combo):
    tag = f'{os.path.basename(rom)}_{combo or "none"}'; fr, ph, sl = (os.path.join(TMP, tag + x) for x in ('.fr', '.pc', '.snd'))
    script = ([f'0:{combo}:3'] if combo else []) + ['5:L', '6:L', '7:M', '8:M', '9:R', '10:R', '11:L', '12:M']
    env = dict(os.environ, QUIET='1', SCRIPT=','.join(script), SHOTSTEP='4096', PCHIST=ph, SNDLOG=sl)
    subprocess.run([EMU, rom, '14', '3', 'x', fr], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=300)
    pcs = {int(l.split()[0], 16) for l in open(ph)}
    frames = [l[:512] for l in open(fr) if len(l) >= 512]
    snd = sum(1 for _ in open(sl)) if os.path.exists(sl) else 0
    return pcs, frames, snd
for rom in sys.argv[1:]:
    base, bf, bs = run(rom, '')
    print(f'== {os.path.basename(rom)}  (plain boot: {len(base)} code addresses, {bs} sound writes)')
    for c in COMBOS[1:]:
        pcs, fr, snd = run(rom, c); new = sorted(pcs - base)
        rng = []; 
        for a in new:
            if rng and a == rng[-1][1] + 1: rng[-1][1] = a
            else: rng.append([a, a])
        print(f'  hold {"+".join(NAME[k] for k in c):6s} new code: {", ".join(f"{a:04X}-{b:04X}" for a, b in rng) or "none":40s} screen {"differs" if fr != bf else "same   "}  sound writes {snd}')
