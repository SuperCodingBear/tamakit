#!/usr/bin/env python3
# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Sound in the web version, first half: the web player (live.wasm, run in Node by tests/web_sound.mjs with the same
button script) logs the same tones as the native emulator, from power-on through the clock set to the hatch tune:
same number of tones, same pitches, each tone's length and the gap before the next within 10 ms (the two take button
presses at slightly different moments, so tones answering a press start a little apart).
Second half, in tests/test_web_app.py (web_sound_flow): the page plays each logged tone at its time on the audio clock.
Skipped when Zig or Node is not here."""
import os, shutil, subprocess, sys, tempfile
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, REPO)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import bases_here as H
from tamakit import emu
if subprocess.run([sys.executable, '-m', 'ziglang', 'version'], capture_output=True).returncode or not shutil.which('node'):
    print('skipped: Zig or Node is not here'); print('0/0 web sound checks (skipped)'); sys.exit(0)
R = os.path.join(REPO, 'tools', 'tamatool_ref'); wasm = os.path.join(tempfile.mkdtemp(prefix='tksnd_'), 'live.wasm')
subprocess.run([sys.executable, '-m', 'ziglang', 'cc', '-target', 'wasm32-wasi', '-O2', '-s', '-mexec-model=reactor', '-I' + R, '-I' + os.path.join(R, 'lib'),
                '-o', wasm, os.path.join(REPO, 'web', 'live.c')] + [os.path.join(R, 'lib', f) for f in ('tamalib.c', 'cpu.c', 'hw.c')], check=True)

def tones(ev, scale):                                # (kind, value) changes -> [(start, length, pitch)] while it sounds
    f = on = 0; cur = None; out = []
    for t, k, v in ev:
        t = float(t) * scale; nf, non = (int(v), on) if k == 'F' else (f, int(v))
        if cur and (not (non and nf) or nf != f): out.append((cur[0], t - cur[0], cur[1])); cur = None
        if non and nf and not cur: cur = (t, nf)
        f, on = nf, non
    return out

res = []
for base in H.bases('P1J', 'P2J'):
    rom = os.path.join(REPO, 'roms', H.files(base)[base]); secs = 330
    nat = tones(emu.run(rom, secs, [], sound=True)['sound'], 32768 / 1e6)          # native log: microseconds
    w = subprocess.run(['node', os.path.join(REPO, 'tests', 'web_sound.mjs'), wasm, rom, str(secs), emu.BOOT], capture_output=True, text=True)
    web = tones([tuple(l.split()) for l in w.stdout.splitlines() if l], 1)            # web log: ticks of 1/32768 s
    n = min(len(nat), len(web))
    pitch = sum(a[2] == b[2] for a, b in zip(nat, web))
    dl = max((abs(a[1] - b[1]) for a, b in zip(nat, web)), default=0) / 32.768
    dg = max((abs((nat[i + 1][0] - nat[i][0]) - (web[i + 1][0] - web[i][0])) for i in range(n - 1) if nat[i][0] > 15 * 32768), default=0) / 32.768
    res.append((f'{base}: the web player logs the native emulator\'s tones over {secs} s (count, pitch, length and spacing within 10 ms)',
                n > 10 and len(nat) == len(web) and pitch == n and dl <= 10 and dg <= 10,
                f'{len(nat)} / {len(web)} tones, {pitch} same pitch, length diff max {dl:.1f} ms, spacing diff max {dg:.1f} ms (after the button script)'))
for name, ok, d in res: print(('PASS ' if ok else 'FAIL ') + name + '  | ' + d)
k = sum(r[1] for r in res); print(f'{k}/{len(res)} web sound checks pass'); sys.exit(0 if k == len(res) else 1)
